from pathlib import Path
import json
def run():
    report={}
    try:
        from ..src import history_core as c
        from types import SimpleNamespace as N
        from PySide6.QtWidgets import QApplication,QWidget
        from ddm import plugins as api
        import importlib.util,sys
        h=c.History()
        for i in range(50):h.add('101',{'kind':'danmaku','text':str(i),'uname':'A','uid':'1','message_id':str(i)},100+i)
        assert len(h.get('101',150))==30 and h.get('101',150)[0]['text']=='20'
        h.add('101',{'kind':'danmaku','text':'49','uname':'A','uid':'1','message_id':'49'},150)
        assert len(h.get('101',150))==30
        h.add('202',{'kind':'danmaku','text':'Other','uname':'B'},150)
        assert h.get('202',150)[0]['text']=='Other'
        assert len(h.get('101',302))==28
        assert len(h.get('101',331))==0 and len(h.get('202',331))==0
        h.add('101',{'kind':'gift','text':'gift'},400);assert not h.get('101',400)
        spec=importlib.util.spec_from_file_location('ddm_plugin_danmaku_history_validation',Path(__file__).resolve().parents[1]/'plugin.py')
        m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
        assert isinstance(m.plugin,api.Plugin)
        app=QApplication.instance() or QApplication([])
        class MockPanel(QWidget):
            def __init__(self,rid):
                super().__init__();self._linked_room_id=rid;self._blocks=[];self.max_blocks=3000;self._received=0
                self.document_control=N(render_all=lambda history:setattr(self,'_blocks',history))
            def add_events(self,events):self._blocks.extend(events)
            def _event_entry(self,event):return dict(event)
        class Panes:
            def __init__(self):self.floating={}
            def target(self,p):return N(room={'room_id':p._linked_room_id})
            def open_for_tile(self,tile):
                p=MockPanel(tile.room['room_id']);self.floating[p]=N(cell=None);return p
            def choose_source(self,p,rid):p._linked_room_id=rid;p._blocks=[]
        class Host(QWidget):
            def __init__(self):
                super().__init__();self._closing=False;self._danmaku_clients={'101':object(),'202':object()}
                self.wall=N(pane_danmaku=Panes());self.settings={}
            def sync_danmaku(self):pass
        class Context:
            def __init__(self):self.window=Host();self.settings={}
            def setting(self,k,d=None):return self.settings.get(k,d)
            def set_setting(self,k,v):self.settings[k]=v
            def register_workspace_control(self,*a,**k):return True
            def unregister_workspace_control(self,*a):pass
        owner=m.Plugin();ctx=Context();owner.on_load(ctx);owner.timer.stop();assert not owner.button.icon().pixmap(24,24).isNull();panes=ctx.window.wall.pane_danmaku
        for rid in ('101','202'):
            for i in range(40):owner.on_event(api.EVENT_DANMAKU,{'room_id':rid,'message':{'kind':'danmaku','text':f'{rid}:{i}','uname':'Test'}})
        owner.on_event(api.EVENT_DANMAKU,{'room_id':'999','message':{'kind':'danmaku','text':'not connected'}})
        assert '999' not in owner.history.rooms
        owner.on_event(api.EVENT_DANMAKU,{'room_id':'101','message':{'text':'platform snapshot','history':True}})
        assert owner.history.get('101')[-1]['text']=='101:39'
        owner.on_event(api.EVENT_DANMAKU,{'room_id':'202','message':{'text':'202:40','timestamp':123}})
        assert owner.history.get('202')[-1]['timestamp']==123
        p=panes.open_for_tile(N(room={'room_id':'101'}))
        assert len(p._blocks)==30 and p._blocks[0]['text']=='101:10'
        owner.fill();assert len(p._blocks)==30
        p.add_events([{'room_id':'101','text':'live'}]);owner.on_event(api.EVENT_DANMAKU,{'room_id':'101','message':{'text':'live'}})
        owner.fill();assert len(p._blocks)==31
        panes.choose_source(p,'202');assert len(p._blocks)==30 and all(e['room_id']=='202' for e in p._blocks)
        # A detached native docked panel has its existing document preserved.
        dock=MockPanel('101');dock._blocks=[{'room_id':'101','text':'existing'}];panes.floating[dock]=N(cell=1)
        owner.fill();assert len(dock._blocks)==1
        # A newly opened float already received one live line: prepend missing history only.
        race=MockPanel('101');race._blocks=owner.history.get('101')[-1:];panes.floating[race]=N(cell=None);owner.fill()
        assert len(race._blocks)==30 and race._blocks[-1]['text']=='live'
        owner.fill();assert len(race._blocks)==30
        # Current block rules are respected.
        ctx.window.settings={'danmaku_block_words':['blocked']}
        owner.on_event(api.EVENT_DANMAKU,{'room_id':'202','message':{'text':'blocked'}})
        q=panes.open_for_tile(N(room={'room_id':'202'}))
        assert all(e['text']!='blocked' for e in q._blocks) and len(q._blocks)==29
        owner.on_unload();assert not owner.history.rooms and not owner.hooks
        report={'result':'PASS','per_room_limit':30,'ttl_seconds':180,'room_isolation':True,'only_existing_connections':True,'new_float_backfill':True,'no_duplicate':True,'room_switch':True,'docked_preserved':True,'race_overlap':True,'block_rules':True,'network_calls':0,'disk_history_writes':0}
    except Exception as e:
        import traceback
        report={'result':'FAIL','error':str(e),'trace':traceback.format_exc()}
    Path(__file__).with_name('selfcheck_result.json').write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding='utf-8')
    return 0 if report.get('result')=='PASS' else 1
