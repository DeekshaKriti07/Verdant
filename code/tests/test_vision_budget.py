"""Synthetic image inputs test scheduling only, not visual model quality."""
from datetime import datetime,timedelta,timezone
import json
from types import SimpleNamespace

from PIL import Image
import pytest

from agent.governor import TokenGovernor,BudgetPause
from agent.studio.creative import read_frames,FrameReading


def test_two_frames_are_separate_metered_requests_with_own_references(tmp_path):
    folder=tmp_path/'dataset/media';folder.mkdir(parents=True)
    for name in ('first.png','second.png'):
        Image.new('RGB',(2,2),(0,0,0)).save(folder/name)
    calls=[]
    class SyntheticClient:
        config=SimpleNamespace(vision_model='synthetic/vision')
        async def structured(self,case,prompt,schema,**kwargs):
            calls.append((json.loads(prompt),kwargs))
            return FrameReading(frame_index=0,on_screen_text='Synthetic text',proposed_change='Synthetic request-specific edit')
    card=[{'asset':'media/first.png'},{'asset':'media/second.png'}]
    readings=read_frames(tmp_path,SyntheticClient(),{'case_id':'synthetic','question':'Inspect the opening.'},card)
    assert len(readings)==len(calls)==2
    assert [asset['asset'] for _,asset in readings]==['media/first.png','media/second.png']
    assert all(len(context['frames'])==len(args['images'])==1 for context,args in calls)
    assert len([entry for entry in card if 'model_observation' in entry])==2


def test_single_frame_can_fit_when_two_frame_reservation_cannot(tmp_path):
    limits={'synthetic':{'daily_tokens':30000,'daily_requests':30,'tokens_per_minute':8000,'requests_per_minute':30,
                         'reset_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}}
    governor=TokenGovernor(tmp_path/'quota.json',limits)
    image={'type':'image_url','image_url':{'url':'data:image/png;base64,synthetic'}}
    payload={'model':'synthetic','messages':[{'role':'user','content':[image,image]}],'max_completion_tokens':512}
    with pytest.raises(BudgetPause,match='per-minute'):governor.reserve('synthetic',payload)
    payload['messages'][0]['content']=[image]
    assert governor.reserve('synthetic',payload)==0
