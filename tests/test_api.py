from fastapi.testclient import TestClient
from aetherlife.server import app
from aetherlife.storage import restore

def test_commands():
    with TestClient(app) as c:
        assert c.get('/').status_code==200
        s=c.post('/api/command',json={'command':'reset','preset':'life-classics','seed':42,'config':{'width':24,'height':24}}).json();sid=s['session']
        def cmd(k,**kw):return c.post('/api/command',json={'command':k,'session':sid,**kw})
        assert cmd('step').json()['tick']==1
        assert cmd('brush',x=0,y=0).json()['field'][0][0]==1
        assert cmd('play').status_code==200;assert cmd('step').status_code==400;assert cmd('pause').status_code==200
        b=c.get('/api/checkpoint').content;assert restore(b).tick>=1
        s2=c.post('/api/checkpoint',content=b).json();assert s2['session']!=sid;assert cmd('step').status_code==400
        assert c.get('/api/png').content.startswith(b'\x89PNG')
        assert c.post('/api/checkpoint',content=b'bad').status_code==400
        assert c.post('/api/command',headers={'origin':'https://example.com'},json={'command':'play'}).status_code==403
        with c.websocket_connect('/ws') as ws:assert ws.receive_json()['session']==s2['session']
