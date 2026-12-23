"""Vicehub clip sharing worker: sends or receives one video file with magic-wormhole.

Run as a separate process by the hub (python share_worker.py send|receive ...), so the Twisted
reactor never shares a process with the hub's web server and "Cancel" is simply killing the process.
It prints one JSON object per line on stdout and, for receive, reads "accept" or "reject" from stdin.

Privacy rule: transfers never go directly between the two PCs. Both sides
  * never open a listening port (no_listen=True) and so advertise no addresses of their own, and
  * ignore every connection hint the other side sends (even relay hints, which could point at a
    server chosen by the other person) and only ever dial the mailbox and transit relay configured here.
The mailbox server and transit relay can still see both IP addresses; the other person cannot.
"""
import argparse, hashlib, json, os, re, site, ssl, sys, tempfile

APPID = 'vicehub.gtahub/clip-share-v1'
MAILBOX = 'wss://relay.magic-wormhole.io/v1'
TRANSIT = 'tcp:transit.magic-wormhole.io:4001'
MAX_BYTES = 500 * 1024 ** 2
EXTS = {'.mp4', '.mkv', '.webm', '.mov'}
CONNECT_TIMEOUT = 90
KEY_PURPOSE = APPID + '/transit-key'


def emit(**kw):
    sys.stdout.write(json.dumps(kw) + '\n'); sys.stdout.flush()


def jdump(d): return json.dumps(d).encode()
def jload(b): return json.loads(b.decode('utf-8'))


def safe_name(raw, fallback='clip'):
    """A plain file name: no folders, no odd characters, only a known video extension."""
    base = re.split(r'[\\/]', str(raw or ''))[-1]
    stem, ext = os.path.splitext(base)
    stem = re.sub(r'[^\w .()-]+', '_', stem).strip(' ._')[:80] or fallback
    if re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?', stem): stem = '_' + stem  # reserved on Windows
    ext = ext.lower()
    return stem + (ext if ext in EXTS else '.mp4')


def looks_like_video(path):
    """Container signature check: ISO base media (mp4/mov) or Matroska/WebM."""
    with open(path, 'rb') as f: head = f.read(12)
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.mp4', '.mov'): return len(head) >= 12 and head[4:8] == b'ftyp'
    if ext in ('.mkv', '.webm'): return head[:4] == b'\x1a\x45\xdf\xa3'
    return False


def unique_path(folder, name):
    stem, ext = os.path.splitext(name); p = os.path.join(folder, name); n = 1
    while os.path.exists(p): n += 1; p = os.path.join(folder, f'{stem} ({n}){ext}')
    return p


def make_transit(cls, relay, reactor):
    """A transit endpoint that cannot reveal or follow addresses: nothing listened on, peer hints dropped."""
    class RelayOnly(cls):
        def add_connection_hints(self, hints):  # the other side's hints are never trusted
            return None
    return RelayOnly(relay, no_listen=True, tor=None, reactor=reactor)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    s = sub.add_parser('send'); s.add_argument('file'); s.add_argument('--name')
    s.add_argument('--wait', type=int, default=900, help='seconds a code stays usable')
    r = sub.add_parser('receive'); r.add_argument('--code', required=True); r.add_argument('--dest', required=True)
    r.add_argument('--wait', type=int, default=45, help='seconds to wait for the sender to answer')
    for p in (s, r):
        p.add_argument('--mailbox', default=MAILBOX); p.add_argument('--relay', default=TRANSIT)
        p.add_argument('--max-bytes', type=int, default=MAX_BYTES)
        p.add_argument('--deps', help='folder holding the magic-wormhole packages')
    args = ap.parse_args(argv)
    if args.deps: add_deps(args.deps)
    trust_windows_certificates()
    try:
        from twisted.internet import task
        import wormhole
    except Exception as e:
        emit(event='error', code='missing', message='Clip sharing needs the magic-wormhole package: ' + str(e)); return 2
    ok = []
    def go(reactor):
        d = (send(reactor, args) if args.mode == 'send' else receive(reactor, args))
        d.addCallback(lambda _: ok.append(1))
        def fail(f):
            from wormhole.errors import WrongPasswordError, LonelyError, ServerConnectionError
            e = f.value
            if isinstance(e, WrongPasswordError): msg, code = 'That code is wrong or has already been used.', 'badcode'
            elif isinstance(e, LonelyError): msg, code = 'The other person never joined.', 'lonely'
            elif isinstance(e, ServerConnectionError): msg, code = 'Could not reach the sharing server. Check your connection.', 'server'
            elif isinstance(e, Declined): msg, code = str(e), 'declined'
            elif isinstance(e, ShareError): msg, code = str(e), 'failed'
            else: msg, code = 'Sharing failed: ' + (str(e) or e.__class__.__name__), 'failed'
            emit(event='error', code=code, message=msg)
        d.addErrback(fail)
        return d
    task.react(go, [])  # exits the process when done
    return 0


def add_deps(folder):
    """Put the private package folder first on sys.path (embedded Python ignores PYTHONPATH).
    addsitedir also runs its .pth files, which pywin32 needs."""
    before = list(sys.path)
    site.addsitedir(folder)
    sys.path[:] = [p for p in sys.path if p not in before] + before


def trust_windows_certificates():
    """The OpenSSL bundled with the sharing packages cannot read the Windows certificate store, so the
    mailbox server's certificate fails to verify. Hand it the store's certificates as a file."""
    if os.name != 'nt' or os.environ.get('SSL_CERT_FILE'): return
    certs = ssl.create_default_context().get_ca_certs(binary_form=True)
    path = os.path.join(tempfile.gettempdir(), 'vicehub-windows-certs.pem')
    part = f'{path}.{os.getpid()}'
    with open(part, 'w', encoding='ascii') as f: f.write(''.join(map(ssl.DER_cert_to_PEM_cert, certs)))
    try: os.replace(part, path)
    except OSError: path = part  # the other transfer is reading it right now
    os.environ['SSL_CERT_FILE'] = path


class ShareError(Exception): pass
class Declined(ShareError): pass


def _inline(fn):
    def call(*a):  # Twisted is imported on first call, after main() has added the package folder
        from twisted.internet.defer import inlineCallbacks
        return inlineCallbacks(fn)(*a)
    return call


@_inline
def send(reactor, args):
    import wormhole
    from twisted.protocols import basic
    from wormhole.transit import TransitSender
    path = args.file
    size = os.path.getsize(path)
    if size <= 0: raise ShareError('That clip is empty.')
    if size > args.max_bytes: raise ShareError(f'Clips over {args.max_bytes // 1024 ** 2} MB can\'t be shared.')
    name = safe_name(args.name or os.path.basename(path))
    w = wormhole.create(APPID, args.mailbox, reactor)
    try:
        w.allocate_code(2)
        code = yield w.get_code()
        emit(event='code', code=code)
        ts = make_transit(TransitSender, args.relay, reactor)
        timer = reactor.callLater(args.wait, lambda: w.close())
        try:
            jload((yield w.get_message()))  # receiver's hello; also proves the codes matched
        finally:
            if timer.active(): timer.cancel()
        emit(event='joined')
        ts.set_transit_key(w.derive_key(KEY_PURPOSE, ts.TRANSIT_KEY_LENGTH))
        hints = yield ts.get_connection_hints()
        w.send_message(jdump({'transit': {'abilities-v1': ts.get_connection_abilities(), 'hints-v1': hints},
                              'offer': {'name': name, 'size': size}}))
        timer = reactor.callLater(args.wait, lambda: w.close())
        try:
            ans = jload((yield w.get_message()))
        finally:
            if timer.active(): timer.cancel()
        if ans.get('answer') != 'ok': raise Declined('The other person declined the clip.')
        emit(event='connecting')
        pipe = yield ts.connect().addTimeout(CONNECT_TIMEOUT, reactor)
        h = hashlib.sha256(); sent = [0]
        def tx(data):
            h.update(data); sent[0] += len(data); emit(event='progress', done=sent[0], total=size); return data
        with open(path, 'rb') as f:
            yield basic.FileSender().beginFileTransfer(f, pipe, transform=tx)
        ack = jload((yield pipe.receive_record()))
        pipe.close()
        if ack.get('ack') != 'ok' or ack.get('sha256') != h.hexdigest():
            raise ShareError('The other side did not confirm a clean copy.')
        emit(event='done', name=name, bytes=size)
    finally:
        try: yield w.close()
        except Exception: pass


@_inline
def receive(reactor, args):
    import wormhole
    from wormhole.transit import TransitReceiver
    os.makedirs(args.dest, exist_ok=True)
    w = wormhole.create(APPID, args.mailbox, reactor)
    try:
        w.set_code(args.code.strip())
        w.send_message(jdump({'hello': 1}))
        timer = reactor.callLater(args.wait, lambda: w.close())
        try:
            msg = jload((yield w.get_message()))
        finally:
            if timer.active(): timer.cancel()
        offer = msg.get('offer') or {}
        name = safe_name(offer.get('name')); size = offer.get('size')
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0: raise ShareError('The offer was not a valid clip.')
        if size > args.max_bytes:
            w.send_message(jdump({'answer': 'deny'}))
            raise Declined(f'The clip is {size // 1024 ** 2} MB, over the {args.max_bytes // 1024 ** 2} MB limit, so it was refused.')
        emit(event='offer', name=name, size=size)
        line = yield _read_line(reactor)
        if line.strip() != 'accept':
            w.send_message(jdump({'answer': 'deny'}))
            raise Declined('You declined the clip.')
        ts = make_transit(TransitReceiver, args.relay, reactor)
        ts.set_transit_key(w.derive_key(KEY_PURPOSE, ts.TRANSIT_KEY_LENGTH))
        hints = yield ts.get_connection_hints()
        w.send_message(jdump({'answer': 'ok', 'transit': {'abilities-v1': ts.get_connection_abilities(), 'hints-v1': hints}}))
        emit(event='connecting')
        pipe = yield ts.connect().addTimeout(CONNECT_TIMEOUT, reactor)
        part = unique_path(args.dest, name + '.part'); h = hashlib.sha256()
        try:
            with open(part, 'wb') as f:
                seen = [0]
                def prog(n):
                    seen[0] += n; emit(event='progress', done=min(size, seen[0]), total=size)
                got = yield pipe.writeToFile(f, size, prog, h.update)
            if got != size: raise ShareError('The connection dropped before the whole clip arrived.')
            yield pipe.send_record(jdump({'ack': 'ok', 'sha256': h.hexdigest()}))
            pipe.close()
            final = unique_path(args.dest, name)
            os.rename(part, final)
            if not looks_like_video(final):
                os.remove(final); raise ShareError('The file was not a real video, so it was deleted.')
            emit(event='done', name=os.path.basename(final), path=final, bytes=size)
        finally:
            if os.path.exists(part): os.remove(part)
    finally:
        try: yield w.close()
        except Exception: pass


def _read_line(reactor):
    from twisted.internet.threads import deferToThread
    return deferToThread(sys.stdin.readline)


if __name__ == '__main__':
    sys.exit(main())
