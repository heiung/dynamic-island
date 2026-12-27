const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const manifest=require("../extension/manifest.json");
const id=crypto.createHash('sha256').update(Buffer.from(manifest.key,'base64')).digest('hex').slice(0,32)
  .replace(/./g,x=>String.fromCharCode(97+parseInt(x,16)));
assert.ok(fs.readFileSync("media.py","utf8").includes(id));
for (const spotify of [false,true]) {
  let message, poll, line="Cánh chim";
  const box={querySelector:sel=>line?{textContent:line}:null,
    querySelectorAll:sel=>line?[{textContent:"Trước"},{textContent:line}]:[]};
  const document={querySelector(sel){
    if (sel.includes("now-playing-widget")) return {querySelector:()=>null};
    if (sel.includes("lyrics-container")||sel.includes("caption-window")) return box;
    if (sel.includes("video")) return {textTracks:[],currentTime:62,duration:240,playbackRate:1.5};
    if (sel.includes("playback-position")) return {textContent:"1:02"};
    if (sel.includes("playback-duration")) return {textContent:"4:00"};
    return null;
  }};
  vm.runInNewContext(fs.readFileSync("extension/read.js","utf8"), {
    document,location:{hostname:spotify?"open.spotify.com":"www.youtube.com"},
    navigator:{mediaSession:{metadata:{title:"Test",artist:"Local"},playbackState:"playing"}},
    MutationObserver:class { observe(){} },setInterval:f=>{poll=f},
    chrome:{runtime:{id,sendMessage:async data=>{message=data}}}
  });
  assert.equal(message.line,line);
  assert.equal(message.position,62);
  assert.equal(message.duration,240);
  assert.equal(message.rate,spotify?1:1.5);
  assert.equal(message.site,spotify?"Spotify":"YouTube");
  line="Dòng tiếp theo";poll();assert.equal(message.line,line);
  line="";poll();assert.equal(message.line,"");assert.equal(message.title,"Test");
  console.log(message.site, "OK");
}
