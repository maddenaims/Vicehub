from pathlib import Path
import random, sys

if Path(__file__).parent.name=='tests':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_mod_workflow import Workflow, hub, mm, mp


def exercise(seed, steps):
    rnd = random.Random(seed)
    case = Workflow()
    case.setUp()
    try:
        vise = case.add('VISE', {'vise_core.dll':'core'})
        hook = case.add('ViceHook', {'ViceHook.dll':'hook','ViceLua.asi':'lua','ViceLuau.asi':'luau'})
        asi = case.add('Plugin', {'demo.asi':'plugin'})
        lua = case.add('Lua', {'demo.lua':'script'})
        cfg = case.add('Config', {'demo.ini':'default'})
        radio = case.add('Radio', {'vi_radio.asi':'radio'})
        player = case.add('Player', {'AppleMusicVI.asi':'player'})
        groups = [[vise,asi],[hook,asi],[lua],[cfg],[vise,player],[hook,player],[]]
        lids = [case.save(*group) for group in groups]
        for p in (case.a,case.b):
            (Path(p['mods'])/'outside.txt').write_text('unmanaged')
        edits={}
        for step in range(steps):
            p = rnd.choice([case.a,case.b])
            pid = p['id']
            index = rnd.randrange(len(lids)+1)
            other=case.b if p==case.a else case.a
            other_root=Path(other['mods']).parent
            untouched={x:x.read_bytes() for x in other_root.rglob('*') if x.is_file()}
            local=Path(p['mods'])
            if (local/'demo.ini').is_file() and rnd.random()<0.6:
                edits[pid]=f'{pid} edit {step}'
                (local/'demo.ini').write_text(edits[pid])
            if rnd.random()<0.2:
                for candidate in (local/'demo.asi',local.parent/'plugins/demo.asi',local/'vi_radio.asi',
                                  local.parent/'plugins/vi_radio.asi',local/'demo.lua'):
                    if candidate.is_file():
                        candidate.unlink()
                        break
            try:
                if index==len(lids):
                    case.apply(None,pid,vanilla=True)
                    case.assertEqual(mm.detect_framework(p)['framework'],'none')
                else:
                    case.apply(lids[index],pid)
                    for mid in groups[index]:
                        pkg = mm.package(hub,mid)[1]
                        case.assertTrue(mm.check_dependencies(hub,pkg,p)['ok'])
                        ins = next(i for i in pkg['installations'] if i['profile']==pid)
                        for rec in ins['files']:
                            case.assertTrue(Path(rec['target']).is_file(), rec['target'])
                if (local/'demo.ini').is_file():
                    case.assertEqual((local/'demo.ini').read_text(),edits.get(pid,'default'))
                case.assertEqual(untouched,{x:x.read_bytes() for x in other_root.rglob('*') if x.is_file()})
                case.assertEqual((local/'outside.txt').read_text(),'unmanaged')
                if step%7==0:
                    check=mp.health(hub,pid)
                    case.assertFalse([r for r in check['rows'] if r['issues']])
            except Exception:
                print('Failed',seed,step,pid,index,flush=True)
                raise
    finally:
        case.doCleanups()
        case.tearDown()


if __name__=='__main__':
    for seed in range(int(sys.argv[1])):
        exercise(seed, int(sys.argv[2]))
        print('Passed seed',seed,flush=True)
