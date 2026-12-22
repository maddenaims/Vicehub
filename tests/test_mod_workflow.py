import io
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import test_hub
from test_hub import hub

mm = hub.mod_manager
mp = hub.mod_profiles


class Workflow(unittest.TestCase):
    tearDown = test_hub.HubTests.tearDown
    profile = test_hub.HubTests.profile

    def setUp(self):
        test_hub.HubTests.setUp(self)
        self.a = self.profile('one')
        self.b = self.profile('two')
        self.mods = Path(self.a['mods'])
        self.running = patch.object(hub.save_manager, 'running_game', return_value={'running': False}).start()
        self.addCleanup(patch.stopall)

    def add(self, name, files, url=''):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for file, value in files.items():
                z.writestr(file, value)
        return mm.import_zip(hub, buf.getvalue(), name, url)['id']

    def save(self, *mods):
        return mp.capture_loadout(hub, dict(profile='one', name=f'Test {len(mp.loadouts_listing(hub))}', mods=list(mods)))['id']

    def apply(self, lid, pid='one', **kw):
        return mp.apply_loadout(hub, dict(loadout=lid, profile=pid, **kw))

    def test_portable_loadout_updates_by_name(self):
        a = self.add('A', {'a.ini':'a'})
        first = mp.capture_loadout(hub, dict(name='Main', mods=[]))
        saved = mp.capture_loadout(hub, dict(name=' main ', mods=[a]))
        self.assertEqual(saved['id'], first['id'])
        self.assertEqual(saved['created'], first['created'])
        self.assertFalse(saved['profile'])
        self.assertEqual(len(mp.loadouts_listing(hub)), 1)
        for pid in ('one', 'two'):
            self.apply(saved['id'], pid)
            self.assertTrue(mp.loadouts_listing(hub, pid)[0]['active'])
        other = mp.capture_loadout(hub, dict(name='Other', mods=[]))
        with self.assertRaises(ValueError):
            mp.rename_loadout(hub, dict(loadout=other['id'], name='Main'))

    def test_external_files_and_edits(self):
        old = self.mods/'test.ini'
        old.write_text('external')
        keep = self.mods/'other.asi'
        keep.write_text('unmanaged')
        lid = self.save(self.add('Settings', {'test.ini':'default'}))
        self.apply(lid)
        old.write_text('mine')
        self.apply(self.save())
        self.assertEqual(old.read_text(), 'external')
        self.apply(lid)
        self.assertEqual(old.read_text(), 'mine')
        self.assertEqual(keep.read_text(), 'unmanaged')

    def test_missing_download_blocks_removal(self):
        self.apply(self.save(self.add('Keep', {'keep.txt':'x'})))
        url = 'https://example.com/mod'
        lid = self.save(dict(url=url,name='Pending'))
        with self.assertRaises(ValueError):
            self.apply(lid)
        self.assertTrue((self.mods/'keep.txt').exists())
        self.add('Resolved', {'new.txt':'x'}, url)
        self.apply(lid)
        self.assertTrue((self.mods/'new.txt').exists())

    def test_cross_launcher_and_repair(self):
        self.add('VISE', {'vise_core.dll':'dummy'})
        lid = self.save(self.add('Example', {'example.asi':'data'}))
        self.apply(lid, 'two')
        path = Path(self.b['mods']).parent/'plugins'/'example.asi'
        self.assertEqual(path.read_text(),'data')
        self.assertFalse((self.mods.parent/'plugins'/'example.asi').exists())
        path.unlink()
        self.apply(lid, 'two')
        self.assertTrue(path.exists())
        self.apply(None, 'two', vanilla=True)
        self.assertEqual(mm.detect_framework(self.b)['framework'], 'none')
        self.apply(lid,'two')
        self.assertTrue(path.exists())

    def test_dependency_retained(self):
        (self.mods/'ViceHook.dll').write_text('manual')
        self.add('Radio', {'vi_radio.asi':'radio'})
        lid = self.save(self.add('Player', {'AppleMusicVI.asi':'player'}))
        self.apply(lid)
        self.apply(lid)
        self.assertTrue((self.mods/'vi_radio.asi').exists())
        self.apply(None,vanilla=True)
        self.assertFalse((self.mods/'vi_radio.asi').exists())

    def test_rollback(self):
        before = self.save(self.add('Before', {'before.txt':'hello'}))
        self.apply(before)
        lid = self.save(self.add('A',{'a.txt':'first'}),self.add('B',{'a.txt':'second'}))
        with self.assertRaises(ValueError):
            self.apply(lid)
        self.assertFalse((self.mods/'a.txt').exists())
        self.assertEqual((self.mods/'before.txt').read_text(),'hello')
        self.assertTrue(next(l for l in mp.loadouts_listing(hub) if l['id']==before)['active'])

    def test_game_running(self):
        self.running.return_value = {'running':True}
        with self.assertRaisesRegex(ValueError,'Close'):
            self.apply(None, vanilla=True)

    def test_wrong_provider_and_network_failure_preserve_loader(self):
        old=self.mods/'ViceHook.dll'
        old.write_text('external')
        mid=self.add('Decoy',{'vise.ini':'stale'})
        self.assertFalse(mm.provides(mm.package(hub,mid)[1],'vise'))
        with self.assertRaisesRegex(ValueError,'does not supply'):
            mm.install_dependency(hub,dict(profile='one',dep='vise',packageId=mid))
        with patch('github_mods.add',side_effect=ValueError('offline')):
            with self.assertRaisesRegex(ValueError,'offline'):
                mm.install_dependency(hub,dict(profile='one',dep='vise'))
        self.assertEqual(old.read_text(),'external')

    def test_mixed_loadout_offers_separate_copies(self):
        lua=self.add('Lua',{'scripts/test.lua':'script'})
        vise=self.add('VISE',{'vise_core.dll':'test'})
        common=self.add('Shared',{'shared.ini':'config'})
        lid=self.save(lua,vise,common)
        alternatives=mp.preview_loadout(hub,lid)['alternatives']
        self.assertEqual([x['excluded'] for x in alternatives],[['Lua'],['VISE']])
        with self.assertRaisesRegex(ValueError,'compatible copy'):
            self.apply(lid)
        self.apply(self.save(*alternatives[0]['mods']))
        self.assertTrue((self.mods/'shared.ini').exists())
        self.assertEqual(len(mp._read_loadout(hub,lid)[1]['mods']),3)

    def test_archive_layout_and_health(self):
        self.add('VISE',{'vise_core.dll':'core'})
        demo=self.add('Demo',{'release/bin/plugins/demo.asi':'x','release/bin/scripts/a.luau':'y','release/install.bat':'no'})
        other=self.add('Other',{'Other-1.3/Other.asi':'a','Other-1.3/Other.ini':'cfg'})
        lid=self.save(demo,other)
        self.apply(lid)
        base=self.mods.parent
        for rel in ('plugins/demo.asi','scripts/a.luau','plugins/Other.asi','plugins/Other.ini'):
            self.assertTrue((base/rel).exists(),rel)
        self.assertFalse((self.mods/'release/install.bat').exists())
        (base/'plugins/demo.asi').unlink()
        self.assertTrue(any(row['issues'] for row in mp.health(hub,'one')['rows']))
        self.assertIn(demo,[item['mod'] for item in mp.preview_loadout(hub,lid)['toInstall']])
        self.apply(lid)
        self.assertFalse(any(row['issues'] for row in mp.health(hub,'one')['rows']))

    def test_editor_changes_round_trip(self):
        mid=self.add('Options',{'options.ini':'[mode]\nvalue=1'})
        lid=self.save(mid)
        self.apply(lid)
        mp.save_mod_config(hub,dict(profile='one',mod=mid,relative='options.ini',content='[mode]\nvalue=2'))
        self.apply(None,vanilla=True)
        self.apply(lid)
        self.assertIn('value=2',(self.mods/'options.ini').read_text())

    def test_managed_originals_survive_removing_lower_override(self):
        dest=self.mods/'a.ini'
        dest.write_text('external')
        ids=[self.add(name,{'a.ini':name}) for name in ('a','b','c')]
        for mid in ids:
            mm.install(hub,dict(profile='one',mod=mid,allowOverrides=True))
        for index,expected in [(1,'c'),(2,'a'),(0,'external')]:
            mm.remove(hub,dict(profile='one',mod=ids[index]))
            self.assertEqual(dest.read_text(),expected)

    def test_single_install_and_rollback(self):
        self.add('VISE',{'vise_core.dll':'core'})
        self.add('Radio',{'vi_radio.asi':'data'})
        mid=self.add('Music',{'AppleMusicVI.asi':'test'})
        args=dict(profile='one',mod=mid,installFixes=True)
        original=hub.backup_copy
        def fail(src,dst):
            if dst.name=='AppleMusicVI.asi': raise PermissionError('locked')
            return original(src,dst)
        with patch.object(hub,'backup_copy',side_effect=fail):
            with self.assertRaisesRegex(PermissionError,'locked'):
                mp.install_single(hub,args)
        self.assertEqual(mm.detect_framework(self.a)['framework'],'none')
        self.assertFalse(mp._installed_zip_mods_for_profile(hub,'one'))
        mp.install_single(hub,args)
        self.assertEqual(len(mp._installed_zip_mods_for_profile(hub,'one')),3)

    def test_missing_loader_repair_and_capture(self):
        vise=self.add('VISE',{'vise_core.dll':'core'})
        hook=self.add('ViceHook',{'ViceHook.dll':'hook'})
        lid=self.save(vise)
        self.apply(lid)
        (self.mods.parent/'vise_core.dll').unlink()
        self.apply(lid)
        self.assertTrue((self.mods.parent/'vise_core.dll').exists())
        self.apply(self.save(hook))
        cap=mp.capture_loadout(hub,dict(profile='one',name='Capture'))
        self.assertEqual([x['mod'] for x in cap['mods']],[hook])

    def test_session_import_protects_managed_mods(self):
        self.apply(self.save(self.add('Settings',{'test.ini':'local'})))
        other=Path(self.b['mods'])
        (other/'test.ini').write_text('changed')
        (other/'loose.txt').write_text('manual')
        (other/'ViceHook.dll').write_text('loader')
        hub.session_sync.import_session(hub,'two','one',import_mods=True,remove_extra_mods=True)
        self.assertEqual((self.mods/'test.ini').read_text(),'local')
        self.assertTrue((self.mods/'loose.txt').is_file())
        self.assertFalse((self.mods/'ViceHook.dll').exists())

    def test_legacy_bundled_loader_does_not_override(self):
        hook=self.add('ViceHook',{'ViceHook.dll':'original'})
        mod=self.add('Legacy',{'mods/Legacy.asi':'plugin','mods/ViceHook.dll':'old','install.bat':'no'})
        root,pkg=mm.package(hub,mod)
        pkg['compatibility']['bundlesViceHook']=False
        mm.save(root,pkg)
        self.apply(self.save(hook,mod))
        self.assertEqual((self.mods/'ViceHook.dll').read_text(),'original')
        self.assertTrue((self.mods/'Legacy.asi').exists())
        self.assertFalse((self.mods/'mods').exists())

    def test_membership_uses_latest_entries_preserves_loader(self):
        lid=mp.capture_loadout(hub,dict(profile='one',name='Choice',framework='vicehook',mods=[]))['id']
        ids=[self.add(name,{name+'.ini':name},'https://example.org/'+name) for name in ('one','two')]
        for mid in [*ids,ids[0]]:
            mp.action(hub,'mod-loadout-member',dict(loadout=lid,mod=mid))
        _,data=mp._read_loadout(hub,lid)
        self.assertEqual(data['framework'],'vicehook')
        self.assertEqual([m['mod'] for m in data['mods']],ids)
        mp.action(hub,'mod-loadout-member',dict(loadout=lid,url='https://example.org/one',remove=True))
        self.assertEqual([m['mod'] for m in mp._read_loadout(hub,lid)[1]['mods']],ids[1:])

    def test_shared_mod_folder_blocks_switch(self):
        self.b['mods']=self.a['mods']
        (self.mods/'ViceHook.dll').write_text('manual')
        with self.assertRaisesRegex(ValueError,'shares'):
            self.apply(None,'two',vanilla=True)
        self.assertTrue((self.mods/'ViceHook.dll').exists())

    def test_stale_profile_path_is_not_touched(self):
        self.apply(self.save(self.add('Settings',{'a.ini':'keep'})))
        self.a['exe']=str(self.root/'new'/'launcher.exe')
        self.a['mods']=str(self.root/'new'/'mods')
        Path(self.a['mods']).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError,'previous'):
            self.apply(None,vanilla=True)
        self.assertEqual((self.mods/'a.ini').read_text(),'keep')

    def test_managed_vicehook_install_and_update(self):
        import github_mods as gh
        lid = self.save(self.add('Lua script', {'demo.lua':'print(1)'}))
        def asset(n, name):
            return dict(kind='release', id=str(n), tag='v'+str(n), file=name,
                        prerelease=False, published='2026-01-0'+str(n), notes='')
        choices = [asset(1,'garage.zip'), asset(1,'ViceHook-1.0-windows-x64.zip')]
        def download(h, pick):
            self.assertIn('windows-x64',pick['file'])
            path = self.mods.parent/'runtime.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('bin/ViceHook.dll',pick['tag'])
                z.writestr('bin/ViceLua.asi','lua')
                z.writestr('bin/ViceLuau.asi','luau')
                z.writestr('vicerpf/tool.exe','ignored')
            return path
        with patch.object(gh,'choices',return_value=choices) as search, patch.object(gh,'get',side_effect=download):
            self.apply(lid,installFixes=True)
            self.assertEqual((self.mods/'ViceHook.dll').read_text(),'v1')
            self.assertFalse((self.mods/'vicerpf').exists())
            self.apply(lid,installFixes=True)
            self.assertEqual(search.call_count,1)
            pkg=next(m for m in mm.listing(hub) if m.get('managedDependency'))
            root,data=mm.package(hub,pkg['id'])
            data['latest']={}
            mm.save(root,data)
            choices.insert(0,asset(2,'ViceHook-2.0-windows-x64.zip'))
            self.apply(lid,installFixes=True)
            self.assertEqual((self.mods/'ViceHook.dll').read_text(),'v2')
            root,data=mm.package(hub,pkg['id'])
            self.assertEqual(data['github']['tag'],'v2')
            data['latest']={}
            mm.save(root,data)
            search.side_effect=OSError('offline')
            self.apply(lid,installFixes=True)
            self.assertEqual((self.mods/'ViceHook.dll').read_text(),'v2')

    def test_runtime_assets_exclude_sdk_and_preview(self):
        import github_mods as gh
        sdk=dict(kind='release', prerelease=False, file='VISE-Developer-SDK-1.2-windows-x64.zip')
        bundle=dict(sdk,file='VISE-Runner-Bundle-1.2-windows-x64.zip')
        self.assertEqual(gh.runtime_choices('letilav0/VISE',[sdk,dict(bundle,prerelease=True),bundle]),[bundle])
        with self.assertRaises(ValueError):
            gh.validate_runtime('vicehook',['garage.asi'])

    def test_dependency_download_approved_and_verified(self):
        lid=self.save(self.add('Theme',{'demo.asi':'demo'}))
        def download(h,args):
            self.assertEqual(args['url'],mm.KNOWN_DEPENDENCIES['vise']['repo'])
            return [],self.add('Loader',{'vise_core.dll':'loader'})
        with patch('github_mods.add',side_effect=download) as fetch:
            with self.assertRaisesRegex(ValueError,'Approve'):
                self.apply(lid)
            fetch.assert_not_called()
            self.apply(lid,installFixes=True)
            self.apply(lid,installFixes=True)
            self.assertEqual(fetch.call_count,1)
        self.assertEqual(mm.detect_framework(self.a)['framework'],'vise')
        self.assertTrue((self.mods.parent/'plugins/demo.asi').is_file())

    def test_health_before_play_reports_missing_requirement(self):
        self.add('VISE',{'vise_core.dll':'core'})
        lid=self.save(self.add('Plugin',{'demo.asi':'x'}))
        self.apply(lid)
        (self.mods.parent/'vise_core.dll').unlink()
        result=mp.health(hub,'one',quick=True)
        self.assertTrue(all(r['issues'] for r in result['rows']))
        self.apply(lid)
        self.assertFalse(any(r['issues'] for r in mp.health(hub,'one',quick=True)['rows']))

    def test_file_repair_respects_edits_and_copies_originals(self):
        mid=self.add('Standalone',{'one.bin':'source','two.bin':'second','options.ini':'default'})
        mp.install_single(hub,dict(profile='one',mod=mid))
        (self.mods/'options.ini').write_text('edited')
        (self.mods/'one.bin').write_text('changed')
        (self.mods/'two.bin').unlink()
        plan=mp.health(hub,'one')['repairs']
        self.assertEqual(len(plan),2)
        (self.mods/'one.bin').write_text('newer')
        with self.assertRaisesRegex(ValueError,'changed'):
            mp.repair_files(hub,dict(profile='one',repairs=plan))
        self.assertFalse((self.mods/'two.bin').exists())
        mp.action(hub,'mod-repair-files',dict(profile='one',repairs=mp.health(hub,'one')['repairs']))
        self.assertEqual((self.mods/'one.bin').read_text(),'source')
        self.assertEqual((self.mods/'two.bin').read_text(),'second')
        self.assertEqual((self.mods/'options.ini').read_text(),'edited')
        self.assertTrue(any(f.read_text()=='newer' for f in (hub.DATA/'backups').rglob('one.bin')))
        self.assertFalse(mp.health(hub,'one')['repairs'])

    def test_stale_review_never_applies_newer_edits(self):
        lid=self.save(self.add('A',{'a.ini':'a'}))
        review=mp.preview_loadout(hub,lid)
        mp.edit_membership(hub,dict(loadout=lid,mod=self.add('B',{'b.ini':'b'})))
        with self.assertRaisesRegex(ValueError,'changed'):
            self.apply(lid,revision=review['revision'])
        self.assertFalse(list(self.mods.iterdir()))
        self.apply(lid,revision=mp.preview_loadout(hub,lid)['revision'])
        self.assertEqual(len(list(self.mods.iterdir())),2)

    def test_existing_wrapper_install_moves_config_with_plugin(self):
        (self.mods/'ViceHook.dll').write_text('manual')
        mid=self.add('Wrapped',{'Bundle/Plug.asi':'binary','Bundle/Plug.ini':'original'})
        lid=self.save(mid)
        with patch.object(mm,'automatic_prefix',return_value=''):
            mm.install(hub,dict(profile='one',mod=mid))
        (self.mods/'Bundle/Plug.ini').write_text('local')
        self.assertTrue(mp.health(hub,'one')['rows'][0]['issues'])
        self.assertEqual(mp.preview_loadout(hub,lid)['toInstall'][0]['mod'],mid)
        self.apply(lid)
        self.assertFalse((self.mods/'Bundle/Plug.asi').exists())
        self.assertEqual((self.mods/'Plug.ini').read_text(),'local')
        self.assertEqual((self.mods/'Plug.asi').read_text(),'binary')
        self.assertFalse(mp.health(hub,'one')['rows'][0]['issues'])

    def test_http_browse_upload_apply_check_repair(self):
        import json
        from types import SimpleNamespace

        def call(route,payload=None):
            handler=object.__new__(hub.Handler)
            handler.server=SimpleNamespace(server_port=9000)
            handler.path='/api/'+route
            body=payload if isinstance(payload,bytes) else json.dumps(payload).encode()
            handler.rfile=io.BytesIO(body)
            handler.headers={'Content-Length':str(len(body)),'X-Hub-Token':hub.TOKEN,'Host':'127.0.0.1:9000'}
            result=[]
            handler.respond=lambda data,status=200: result.append((status,data))
            with patch.object(hub,'view',return_value={}):
                if payload is None: handler.do_GET()
                else: handler.do_POST()
            status,data=result[0]
            self.assertEqual(status,200,data)
            return data

        url='https://example.org/theme'
        with patch.object(mm,'browse',return_value=dict(items=[dict(url=url,name='Theme')])):
            self.assertEqual(call('browse')['items'][0]['url'],url)
        lid=call('mod-loadout-save',dict(profile='one',name='Weekend',mods=[]))['savedLoadoutId']
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('theme.asi','test')
        mid=call('mod-upload?name=Theme&filename=Theme.zip&source='+url,buf.getvalue())['added']
        call('mod-loadout-member',dict(loadout=lid,mod=mid))
        self.add('VISE',{'vise_core.dll':'core'})
        review=call('mod-loadout-preview?id='+lid+'&profile=two')
        self.assertEqual(review['fixes'][0]['source'],'library')
        applied=call('mod-loadout-apply',dict(profile='two',loadout=lid,revision=review['revision'],installFixes=True))
        self.assertEqual(applied['loadoutResult']['launcher'],'two')
        self.assertEqual(mm.detect_framework(self.a)['framework'],'none')
        path=Path(self.b['mods']).parent/'plugins/theme.asi'
        path.unlink()
        check=call('mod-health?profile=two')
        self.assertEqual(check['repairs'][0]['mod'],mid)
        call('mod-repair-files',dict(profile='two',repairs=check['repairs']))
        self.assertEqual(path.read_text(),'test')
        self.assertFalse(any(row['issues'] for row in call('mod-health?profile=two')['rows']))

    def test_bundled_apple_radio_does_not_request_another_radio(self):
        mid=self.add('Apple Music VI',{'AppleMusicVI.asi':'vi_radio','AppleMusicVI/AppleRadio.dll':'vi_radio','AppleMusicVI/vi_radio.toml':'config','README.md':'disable vi_radio'})
        (self.mods/'ViceHook.dll').write_text('manual')
        lid=self.save(mid)
        self.assertEqual(mp.preview_loadout(hub,lid)['fixes'],[])
        self.apply(lid)
        self.assertTrue(mm.check_dependencies(hub,mm.package(hub,mid)[1],self.a)['ok'])

    def test_failed_source_identifies_mod_and_removal_keeps_package(self):
        mid=self.add('Campers',{'scripts/Campers/main.lua':'test'})
        other=self.add('Keep',{'options.ini':'ok'})
        lid=self.save(mid,other)
        with patch('github_mods.add',side_effect=ValueError('GitHub repository not found')):
            with self.assertRaises(mm.DependencyError) as err:
                self.apply(lid,installFixes=True)
        detail=err.exception.detail
        self.assertEqual(detail['requiredBy'],[dict(mod=mid,name='Campers')])
        self.assertEqual(detail['repo'],'0x000NULL/vicehook')
        self.assertIn('ViceHook',str(err.exception))
        mp.edit_membership(hub,dict(loadout=lid,mod=mid,remove=True))
        self.assertEqual([e['mod'] for e in mp._read_loadout(hub,lid)[1]['mods']],[other])
        self.assertEqual(mm.package(hub,mid)[1]['name'],'Campers')

    def test_missing_vise_bridge_matches_only_installed_core(self):
        runner=self.mods.parent
        core=runner/'vise_core.dll'
        core.write_text('installed')
        self.add('VISE',{'bundle/vise_core.dll':'other','bundle/ViceHook.dll':'wrong'})
        self.assertFalse(mp.health(hub,'one')['repairs'])
        self.add('VISE matched',{'bundle/vise_core.dll':'installed','bundle/ViceHook.dll':'bridge'})
        check=mp.health(hub,'one',quick=True)
        self.assertTrue(check['repairs'][0]['bridge'])
        mp.repair_files(hub,dict(profile='one',repairs=check['repairs']))
        self.assertEqual((runner/'ViceHook.dll').read_text(),'bridge')
        self.assertFalse((self.mods/'ViceHook.dll').exists())
        self.assertFalse(mp.health(hub,'one')['repairs'])
        mm.swap_launcher_framework(hub,self.a,'none')
        self.assertFalse((runner/'ViceHook.dll').exists())
        mm.swap_launcher_framework(hub,self.a,'vise')
        self.assertEqual((runner/'ViceHook.dll').read_text(),'bridge')

    def test_vise_script_library_repair_and_loadout(self):
        runner=self.mods.parent
        (runner/'vise_core.dll').write_text('core')
        library=runner/'scripts/lib'
        library.mkdir(parents=True)
        (library/'custom.luau').write_text('user')
        self.add('VISE',{'bundle/vise_core.dll':'core','bundle/scripts/lib/custom.luau':'different',
                         'bundle/scripts/lib/ui_kit.luau':'kit','bundle/scripts/lib/ui_kit_atlas.png':'atlas',
                         'bundle/scripts/examples/demo.luau':'example'})
        repairs=[x for x in mp.health(hub,'one',quick=True)['repairs'] if 'viseLibrary' in x]
        self.assertEqual(len(repairs[0]['viseLibrary']),2)
        mp.repair_files(hub,dict(profile='one',repairs=repairs))
        self.assertEqual((library/'custom.luau').read_text(),'user')
        self.assertEqual((library/'ui_kit_atlas.png').read_text(),'atlas')
        self.assertFalse((runner/'scripts/examples/demo.luau').exists())
        (library/'ui_kit.luau').unlink()
        lid=self.save(self.add('Menu',{'menu.luau':'test'}))
        self.assertEqual(len(mp.preview_loadout(hub,lid)['viseLibrary']),1)
        self.apply(lid)
        self.assertEqual((library/'ui_kit.luau').read_text(),'kit')
        self.assertEqual((library/'custom.luau').read_text(),'user')
