chrome.runtime.onMessage.addListener((data, sender, done) => {
  if (sender.id !== chrome.runtime.id ||
      !/^https:\/\/(www\.youtube\.com|music\.youtube\.com|open\.spotify\.com)\//.test(sender.url)) return;
  fetch('http://127.0.0.1:49378/line', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify(data), credentials:'omit', redirect:'error',
    signal: AbortSignal.timeout(1400)
  }).then(r=>done(r.ok),()=>done(false));
  return true;
});
