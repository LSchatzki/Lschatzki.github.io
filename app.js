const $=s=>document.querySelector(s),c=$('canvas'),g=c.getContext('2d'),tools=$('.tools'),pi=Math.PI,{sin,cos,sqrt,abs}=Math;
let w,h,drag=null,paused=matchMedia('(prefers-reduced-motion: reduce)').matches,angle=.48,tilt=.59,mode=0,points=[];
const go=id=>document.getElementById(id).scrollIntoView({behavior:'smooth'});
function resize(){let d=Math.min(devicePixelRatio,2);w=c.clientWidth;h=c.clientHeight;c.width=w*d;c.height=h*d;g.setTransform(d,0,0,d,0,0);draw()}
function start(){
tools.innerHTML='<b></b><button id=next>Change mode</button><button id=pause></button><span>Drag to rotate</span>';
harmonic();
$('#next').onclick=()=>{mode=(mode+1)%3;harmonic();draw()};
const btn=$('#pause');
btn.textContent=paused?'Play':'Pause';
btn.onclick=()=>{paused=!paused;btn.textContent=paused?'Play':'Pause'};
resize()}
function harmonic(){
$('.tools b').textContent=['Y₄³','Y₃²','Y₅⁴'][mode];points=[];
let m=[3,2,4][mode],max=Math.pow(m/(m+1),m/2)/sqrt(m+1);
for(let j=0;j<194;j++){let t=(j+.5)*pi/194,s=sin(t),z=cos(t);
for(let i=0;i<368;i++){let a=i*2*pi/368,v=Math.pow(s,m)*z*cos(m*a)/max,r=abs(v);if(r<.014)continue;
points.push([r*s*cos(a),r*s*sin(a),r*z,v>0?1:0,r,j,i,sin(i*31.4+j*91.7)*.32,cos(i*13.8+j*44.3)*.32])}}
}
const ink=['#b24b1c','#14585b'];
// Warm the page-specific assets on intent without competing with initial rendering.
if (!navigator.connection?.saveData) {
  const assets={'wall/':['wall/cork.webp','wall/pushpin.svg'],'notes/':['notes/kalam.woff2']};
  for (const link of document.querySelectorAll('nav a[href="wall/"], nav a[href="notes/"]')) {
    let warmed=false;
    function warm(){
      if(warmed)return;
      warmed=true;
      for(const href of assets[link.getAttribute('href')]){
        const hint=document.createElement('link');
        hint.rel='prefetch'; hint.href=href;
        if(href.endsWith('.woff2')) hint.crossOrigin='anonymous';
        document.head.append(hint);
      }
    }
    for(const event of ['pointerenter','focus','touchstart']) link.addEventListener(event,warm,{once:true,passive:true});
  }
}
function rotor(){

const S=Math.min(w*.516,h*.485),C=cos(angle),A=sin(angle),T=cos(tilt),B=sin(tilt);
const strokes=[new Path2D(),new Path2D()];
let previous;
for(const q of points){
 const x=C*q[0]-A*q[1],y=A*q[0]+C*q[1],z=B*y+T*q[2],r=q[4];
 const px=w/2+S*(.9*x-.436*(T*y-B*q[2]))+q[7],py=h/2+S*(.436*x+.9*(T*y-B*q[2]))+q[8];
 const size=(.58+r*1.25)*Math.max(.73,S/340);
 g.globalAlpha=.11+.51*r+.14*z;
 g.fillStyle=ink[q[3]];
 g.fillRect(px,py,size,size*.88);
 if(q[5]%5===0){
 const path=strokes[q[3]];
 if(previous&&previous[5]===q[5]&&previous[6]+1===q[6]&&previous[3]===q[3])path.lineTo(px,py);
 else path.moveTo(px,py);
 previous=q;
 }
}
g.lineWidth=.72;g.globalAlpha=.37;
strokes.forEach((path,i)=>{g.strokeStyle=ink[i];g.stroke(path)});
g.globalAlpha=1}
function draw(){if(!w)return;g.clearRect(0,0,w,h);rotor()}
c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.offsetX,e.offsetY]};
function move(e){
 if(!drag)return;
 const x=e.offsetX,y=e.offsetY;
 angle+=(x-drag[0])*.01;tilt+=(y-drag[1])*.01;
 drag=[x,y];draw()
}
c.onpointermove=move;c.onlostpointercapture=()=>drag=null;
let last=0;function frame(t){if(!drag&&!paused&&t-last>42&&scrollY<innerHeight){angle+=Math.min(t-last,80)*.00017;last=t;draw()}requestAnimationFrame(frame)}
onresize=resize;start();requestAnimationFrame(frame)

const header=$('header');
function updateHeader(){header.classList.toggle('scrolled',scrollY>0)}
window.addEventListener('scroll',updateHeader,{passive:true});
window.addEventListener('pageshow',updateHeader);

// Align the bottom of the printed letters, excluding descenders, to the paper.
const gridStep=16;
const measure=document.createElement('canvas').getContext('2d');
const markers=[...document.querySelectorAll('nav > a:first-child,.brand span,.first-name span,.surname,main p,h2,summary,details .text,footer button,.primary,.tools #next')].map(el=>{
 const mark=document.createElement('span');
 mark.className='baseline';
 mark.setAttribute('aria-hidden','true');
 const box=el.closest('.first-name,.tools')||el;
 if(!el.closest('nav'))box.classList.add('grid-text');
 return {mark,box,el};
});
function inkBottom({el,mark}){
 const style=getComputedStyle(el);
 measure.font=style.fontStyle+' '+style.fontWeight+' '+style.fontSize+' '+style.fontFamily;
 // Let tails fall below the ruling. Use the median of the remaining glyphs
 // so one rounded letter or punctuation mark cannot lift a whole paragraph.
 const letters=[...new Set(el.textContent.match(/[A-Za-z]/g)||[])].filter(ch=>!/[gjpqyQJ]/.test(ch));
 const depths=letters.map(ch=>measure.measureText(ch).actualBoundingBoxDescent||0).sort((a,b)=>a-b);
 const depth=depths[Math.floor(depths.length/2)]||0;
 return mark.getBoundingClientRect().top+Math.max(0,depth);
}
function alignGrid(){

 for(const {mark,el} of markers)if(!mark.isConnected)el.prepend(mark);
 const [nav,...lines]=markers;
 const top=header.getBoundingClientRect().top;
 const origin=Math.round(inkBottom(nav)-top);
 const x=$('.copy').getBoundingClientRect().left;
 const offsets=lines.map(item=>{
   const {mark,box}=item;
   if(!mark.getClientRects().length)return 0;
   const y=inkBottom(item)+(header.contains(box)?-top:scrollY)-(parseFloat(box.style.getPropertyValue('--snap'))||0);
   return Math.round((y-origin)/gridStep)*gridStep+origin-y;
 });
 document.body.style.setProperty('--grid-x',Math.round(x)+'px');
 document.body.style.setProperty('--grid-y',origin+'px');
 lines.forEach(({box},i)=>box.style.setProperty('--snap',offsets[i]+'px'));
}
alignGrid();
document.fonts.ready.then(alignGrid);
new ResizeObserver(alignGrid).observe($('main'));
window.addEventListener('resize',alignGrid);
new ResizeObserver(alignGrid).observe(tools);
document.querySelectorAll('details').forEach(item=>item.addEventListener('toggle',alignGrid));
