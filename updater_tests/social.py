"""Synthetic social posts only. This test does not call any provider."""
import threading,sys,tempfile,json,time,datetime
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import references as r,team,timeline
stop=threading.Event()
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
topic='vertical how to'
urls=['https://www.youtube.com/shorts/ABC1234_abc','https://www.instagram.com/reel/demo123/','https://www.tiktok.com/@demo/video/123456789012']
with tempfile.TemporaryDirectory() as td,patch.object(r,'DB',Path(td)/'profiles.json'):
    state={}
    with patch.object(r,'social_get',side_effect=AssertionError('no network without consent')):
        r.trends(dict(provider='links',topic=topic,posts='\n'.join(urls+urls+['https://other.invalid','https://www.instagram.com/reel/old/|2000-01-01'])),state,stop)
        assert len(state['social']['items'])==3 and len(state['social']['issues'])==2
        assert all(not x['title'] for x in state['social']['items'])
    with patch.object(r,'social_get',side_effect=OSError('offline')):
        r.trends(dict(provider='links',online=True,posts='\n'.join(urls)),state,stop)
        assert len(state['social']['items'])==3 and len(state['social']['issues'])==2
    responses=[{'items':[{'id':{'videoId':'ABC1234_abc'}}]}, {'items':[{'id':'ABC1234_abc','snippet':{'title':'Demo','publishedAt':now,'channelTitle':'Example'},'statistics':{'viewCount':'100'}}]}]
    with patch.object(r,'social_get',side_effect=[json.dumps(x) for x in responses]):
        r.trends(dict(provider='youtube',online=True,apiKey='1234567890abcdef',topic=topic),state,stop)
        assert state['social']['items'][0]['views']==100 and '1234567890abcdef' not in str(state)
    class Local:
        mode='local'
        def ask(self,p,v=None):
            if v:return {'description':'wide shot'}
            return {'genre':'tutorial'}
    state['media']=[dict(seconds=1)]
    r.detect({},state,Local(),lambda *a:b'v',stop)
    assert state['suggestion']['topic']=='tutorial'
    assert not r.describe(SimpleNamespace(ask=lambda *a:{'bad':0}),'',b'v',stop)
    seq=iter([{},dict(approve='true')])
    assert team.checked(lambda _:next(seq),dict(approve=bool),'test',stop,True)['approve']
    try:team.checked(lambda _: {},dict(approve=bool),'test',stop,True)
    except ValueError:pass
    else:raise AssertionError('an empty vote cannot pass')
    start=time.monotonic()
    try:timeline.tool([sys.executable,'-c','import time;time.sleep(10)'],timeout=.3)
    except ValueError as e:assert 'timed out' in str(e)
    else:raise AssertionError('timeout not enforced')
    assert time.monotonic()-start<5
print('Social source rules, privacy, schema recovery, approval and timeout tests passed')
