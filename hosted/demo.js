const video = document.querySelector('video');
// Keep the accessible speech track separate from the original on-screen labels.
if (window.VTTCue && video.addTextTrack) {
  const track = video.addTextTrack('captions', 'English', 'en');
  track.mode = 'hidden';
  for (const [start,end,text] of narration) {
    const cue = new VTTCue(start,end,text);
    // Keep live captions away from the example buttons and the result banner.
    cue.line = start < 60 ? -2 : 0;
    track.addCue(cue);
  }
}
const chapters = [
  [0,'Launch from GitHub'], [16,'Allow · lodash'], [27,'Quarantine · urllib3'],
  [38,'Block · minimist'], [49,'Compare live results'], [60,'Full gateway'],
  [67,'Clone and run'], [100,'Signed npm decisions'], [136,'Signed PyPI decisions'],
  [172,'Invented package name'], [189,'Simulated registration'], [202,'Sandbox isolation'],
  [224,'Team and AI disclosure']
];
const notice = document.querySelector('#notice');
function unavailable() {
  notice.textContent = 'Playback unavailable. Use Download MP4 to watch the file.';
}
video.addEventListener('error', unavailable);
if (video.error) unavailable();
const buttons = chapters.map(([seconds,title])=>{
  const button = document.createElement('button');
  const stamp = document.createElement('time');
  stamp.textContent = Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
  button.append(stamp,title);
  button.onclick = ()=>{
    video.currentTime = seconds;
    video.play().catch(error=>{
      if(error.name!=='AbortError') notice.textContent='Press Play on the video to continue.';
    });
    if(matchMedia('(max-width:960px)').matches) video.scrollIntoView({block:'nearest'});
  };
  document.querySelector('section').append(button);
  return button;
});
function highlight(){
  buttons.forEach((button,i)=>button.setAttribute('aria-current',
    video.currentTime>=chapters[i][0] && video.currentTime<(chapters[i+1]?.[0]??Infinity)));
}
video.addEventListener('playing',()=>{notice.textContent=''});
video.addEventListener('timeupdate',highlight);
highlight();
