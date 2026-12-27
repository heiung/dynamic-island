(() => {
  const spotify = location.hostname === 'open.spotify.com';
  const one = (sel, root=document) => root.querySelector(sel);
  const text = node => (node?.textContent || '').replace(/\s+/g,' ').trim();
  const seconds = el => {
    const s = text(el);
    return /^\d+(?::\d\d){1,2}$/.test(s) ? s.split(':').reduce((v,n)=>v*60+Number(n),0) : NaN;
  };
  let previous = '', sent = 0, root, observer;
  function sample() {
    const m = navigator.mediaSession?.metadata;
    let line = '', title = '', artist = '', box, timing;
    if (spotify) {
      const player = one('[data-testid="now-playing-widget"], [data-testid="now-playing-bar"]');
      if (!player || navigator.mediaSession?.playbackState === 'paused') return;
      timing = {position:seconds(one('[data-testid="playback-position"]')),
        duration:seconds(one('[data-testid="playback-duration"]')),rate:1,playing:true};
      title = text(one('[data-testid="context-item-link"]', player)) || m?.title;
      artist = text(one('[data-testid="context-item-info-subtitles"]',player)) || m?.artist;
      box = one('[data-testid="lyrics-container"], [data-testid="lyrics-page"], [data-testid="lyrics-view"]') ||
        one('[data-testid="lyrics-line"]')?.parentElement;
      const active = '[data-testid="lyrics-line"][data-active="true"], [data-testid="lyrics-line"][aria-current="true"], [data-testid="lyrics-line"][data-testid-active="true"], [data-testid="lyrics-line"].lyrics-lyricsContent-active, .lyrics-lyricsContent-active, [data-testid="lyrics-line-active"], [data-testid="lyrics-line"][class*="-active" i], [data-testid="lyrics-line"][class*="_active" i], [data-testid="lyrics-line"][data-state="active"], [data-testid="lyrics-line"][aria-current="time"]';
      line = text(one(active,box || document));
      if (!line && box) {
        const lines = [...box.querySelectorAll('[data-testid="lyrics-line"]')];
        const bright = lines.filter(el => {
          const rgb = getComputedStyle(el).color.match(/[\d.]+/g)?.map(Number) || [];
          return rgb.length >= 3 && rgb.slice(0,3).every(n=>n>237) && (rgb[3] ?? 1) > .92;
        });
        if (bright.length === 1) line = text(bright[0]);
      }
    } else {
      const video = one('#movie_player video') || one('video');
      if (!video || video.paused || video.ended) return;
      timing = {position:video.currentTime,duration:video.duration,rate:video.playbackRate,playing:true};
      title = m?.title || text(one('ytd-watch-metadata h1, ytmusic-player-bar .title')) || document.title.replace(/ - YouTube.*$/, '');
      artist = m?.artist || text(one('#owner #channel-name'));
      box = one('.ytp-caption-window-container') || one('.caption-window')?.parentElement;
      const rows = box?.querySelectorAll('.caption-visual-line');
      if (rows?.length) line = text(rows[rows.length-1]);
      else if (box) line = text(box);
      if (!line) {
        for (const track of video.textTracks || []) {
          if (track.mode === 'showing' && track.activeCues?.length) {
            line = text(track.activeCues[0].getCueAsHTML());
            break;
          }
        }
      }
    }
    if (box !== root) {
      observer?.disconnect();
      root = box;
      if (root) {
        observer = new MutationObserver(sample);
        observer.observe(root, {subtree:true, childList:true, characterData:true, attributes:spotify,
          ...(spotify ? {attributeFilter:['aria-current','class','data-active']} : {})});
      }
    }
    if (!title) return;
    const data = {site:spotify?'Spotify':'YouTube', title:title.slice(0,350),
      artist:(artist || '').slice(0,160), line:line.slice(0,450)};
    const key = JSON.stringify(data);
    if (key === previous && Date.now()-sent < 850) return;
    if (Number.isFinite(timing.duration) && Number.isFinite(timing.position)) Object.assign(data,timing);
    sent = Date.now();
    previous = key;
    if (chrome.runtime?.id) chrome.runtime.sendMessage(data).catch(()=>{});
  }
  setInterval(sample, 450);
  sample();
})();
