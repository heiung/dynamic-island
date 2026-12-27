"""Silent, temporary SMTC source for testing live Windows integration."""
from pathlib import Path
import sys, asyncio, time, json, http.client
sys.coinit_flags=0
import faulthandler
faulthandler.dump_traceback_later(10,exit=True)
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/".deps"),str(root/"tests/.lib")]
import winrt.windows.storage,winrt.windows.media
winrt.windows.storage.__path__.append(str(root/'.deps/winrt/windows/storage'))
winrt.windows.media.__path__.append(str(root/'tests/.lib/winrt/windows/media'))
from media import Manager, Media, ORIGIN, PORT, matching, artwork
from PySide6.QtCore import Qt
from winrt.windows.media.playback import MediaPlayer
from winrt.windows.media import MediaPlaybackType,MediaPlaybackStatus as Status, SystemMediaTransportControlsTimelineProperties as Timeline
from winrt.windows.storage.streams import RandomAccessStreamReference
from winrt.windows.storage import StorageFile
from datetime import timedelta

def caption(origin):
    conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=2)
    conn.request("POST","/line",json.dumps(dict(title="Kenamic Test",artist="Local",site="YouTube",line="Thử đồng bộ phụ đề")),{"Content-Type":"application/json","Origin":origin})
    status=conn.getresponse().status
    conn.close()
    return status

async def main():
    assert caption("https://invalid.example")==403
    assert caption(ORIGIN)==204
    print("Caption loopback OK")
    mgr=await Manager.request_async()
    if any(s.get_playback_info().playback_status==4 for s in mgr.get_sessions()):
        print("Skipping silent session: a player is active")
        return
    player=MediaPlayer()
    player.command_manager.is_enabled=False
    ctl=player.system_media_transport_controls
    ctl.is_enabled=True
    ctl.is_play_enabled=ctl.is_pause_enabled=ctl.is_next_enabled=ctl.is_previous_enabled=True
    events=[]
    def pressed(sender,args):
        events.append(args.button.name)
    def seeked(sender,args):
        events.append(args.requested_playback_position.total_seconds())
    btn=ctl.add_button_pressed(pressed)
    seek=ctl.add_playback_position_change_requested(seeked)
    updater=ctl.display_updater
    updater.type=MediaPlaybackType.MUSIC
    updater.music_properties.title="Kenamic Test"
    updater.music_properties.artist="Local"
    updater.thumbnail=RandomAccessStreamReference.create_from_file(await StorageFile.get_file_from_path_async(str(root/"assets/vietnam.png")))
    updater.update()
    timeline=Timeline()
    timeline.position=timedelta(seconds=25)
    timeline.end_time=timeline.max_seek_time=timedelta(seconds=100)
    ctl.update_timeline_properties(timeline)
    ctl.playback_status=Status.PLAYING
    listener=Media()
    samples=[]
    listener.update.connect(lambda tr: samples.append(tr.elapsed()) if tr.title=="Kenamic Test" else None,Qt.DirectConnection)
    task=asyncio.create_task(listener.run())
    try:
        await asyncio.sleep(1.6)
        s=mgr.get_current_session()
        assert s
        props=await s.try_get_media_properties_async()
        assert props.title=="Kenamic Test"
        print("SMTC",props.title,s.get_playback_info().playback_status,s.get_timeline_properties().position)
        assert await artwork(props.thumbnail)
        print("Thumbnail OK")
        await asyncio.sleep(1.5)
        print("Elapsed from repeated native samples:",[round(v,2) for v in samples])
        assert len(samples)>2 and samples[-1]-samples[0]>1.5
        assert all(a<b for a,b in zip(samples,samples[1:]))
        assert (await s.try_get_media_properties_async()).title=="Kenamic Test"
        for action in ("toggle_play_pause","skip_next","skip_previous","pause","play"):
            if action=="play":
                ctl.playback_status=Status.PAUSED
                await asyncio.sleep(.25)
            result=await getattr(s,"try_"+action+"_async")()
            print(action,result)
            await asyncio.sleep(.1)
        print("seek",await s.try_change_playback_position_async(500000000))
        await asyncio.sleep(.4)
        print("Actions received by silent player:",events)
        assert all(action in events for action in ("PLAY","PAUSE","NEXT","PREVIOUS",50.0))
    finally:
        ctl.remove_button_pressed(btn)
        ctl.remove_playback_position_change_requested(seek)
        listener.stopping=True
        await task
        ctl.playback_status=Status.STOPPED
        ctl.is_enabled=False
        player.close()

asyncio.run(main())
