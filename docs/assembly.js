// Orthographic renderer. Geometry is projected from the X/Z deck plane,
// with independent elevation for the lid, circuit board and heat sink.
(() => {
  const canvas = document.querySelector('#assembly');
  const ctx = canvas.getContext('2d');
  const pi = Math.PI, tau = 2*pi, sin=Math.sin, cos=Math.cos;
  const home = .738, slope = .48;
  let angle=home, c, s, g, baseY, bright, seed;
  const random=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296);
  const textures={};
  function grain(name) {
    if (!textures[name]) {
      seed=734;
      const a=document.createElement('canvas');
      a.width=1024;a.height=1024;
      const t=a.getContext('2d'), data=t.createImageData(1024,1024);
      for (let y=0;y<1024;y++) {
        let v=0;
        const band=random()-.5;
        for (let x=0;x<1024;x++) {
          v=.948*v+random()-.5;
          const color=(v*.24+band*.35+random()*.24)>.12?255:0;
          const k=(y*1024+x)*4;
          data.data[k]=data.data[k+1]=data.data[k+2]=color;
          data.data[k+3]=Math.min(40,Math.abs(v*10+band*8+random()*6));
        }
      }
      t.putImageData(data,0,0);
      textures[name]=a;
    }
    return textures[name];
  }
  function linear(x1,y1,x2,y2,stops) {
    const a=g.createLinearGradient(x1,y1,x2,y2);
    stops.forEach(([k,v])=>a.addColorStop(k,v));
    return a;
  }
  function fill(color) {g.fillStyle=color;g.fill()}
  function stroke(color,width=1) {g.strokeStyle=color;g.lineWidth=width;g.stroke()}
  function rect(x,y,w,h,r,color,border,width) {
    g.beginPath();g.roundRect(x,y,w,h,r);
    if(color) fill(color);if(border)stroke(border,width);
  }
  function line(points,color,width=1) {
    g.beginPath();for(const p of points) g.lineTo(...p);stroke(color,width);
  }
  function poly(points,color,edge,w) {
    g.beginPath();for(const p of points) g.lineTo(...p);
    g.closePath();fill(color);if(edge)stroke(edge,w);
  }
  function circle(x,y,r,color,edge,w) {
    g.beginPath();g.arc(x,y,r,0,tau);fill(color);if(edge)stroke(edge,w);
  }
  function glow(x,y,w,h,color) {
    g.save();g.translate(x,y);g.scale(w,h);
    const a=g.createRadialGradient(0,0,0,0,0,1);
    a.addColorStop(0,color);a.addColorStop(1,color.slice(0,7)+'00');
    circle(0,0,1,a);g.restore();
  }
  const point=(x,z,h=0)=>[400+c*x-s*z,baseY+(s*x+c*z)*slope-h];
  function deck(h,draw) {
    g.save();g.transform(c,s*slope,-s,c*slope,400,baseY-h);draw();g.restore();
  }
  function face(x,z,nx,nz,top,draw) {
    const facing=s*nx+c*nz;
    if(facing<.02)return;
    const [X,Y]=point(x,z,top);
    g.save();g.transform(facing,(s*nz-c*nx)*slope,0,1,X,Y);draw();g.restore();
  }
  // Project a rounded rectangular extrusion and split it at both silhouette tangents.
  function outline(w,d,r,h,ox=0,oz=0) {
    const pts=[];
    for(let n=0;n<4;n++) {
      const cx=ox+([0,3].includes(n)?w-r:r-w), cz=oz+(n<2?d-r:r-d);
      for(let i=0;i<=24;i++) {
        const t=pi/2*(n+i/24);
        pts.push(point(cx+r*cos(t),cz+r*sin(t),h));
      }
    }
    let lo=0,hi=0;
    pts.forEach(([x],i)=>{if(x<pts[lo][0])lo=i;if(x>pts[hi][0])hi=i});
    const front=[];
    for(let i=hi;;i=(i+1)%pts.length){front.push(pts[i]);if(i===lo)break}
    return {front,pts,x0:pts[lo][0],x1:pts[hi][0]};
  }
  const lower=(path,n)=>path.map(([x,y])=>[x,y+n]);
  function band(front,drop,paint,edge) {
    poly([...front,...lower(front,drop).reverse()],paint,edge,.65);
  }
  function rim(half,r,h,t,core=false) {
    const {front,x0,x1}=outline(half,half,r,h);
    const middle=(point(half-r,half-r)[0]-x0)/(x1-x0);
    const stops=core?[
      [0,'#792600'],[.01,'#ffb735'],[.018,'#d84c00'],[.05,'#6a1600'],[.07,'#ff7302'],[.11,'#b03c00'],
      [.20,'#7a2000'],[.27,'#d14a00'],[.36,'#ff7500'],[.42,'#7f2100'],[.55,'#fb6900'],[.67,'#9e2500'],
      [.77,'#ff7600'],[.9,'#862400'],[.975,'#ff7200'],[.99,'#ffca49'],[1,'#b33800']
    ]:bright?[
      [0,'#4d4a4c'],[.014,'#e6e4e7'],[.03,'#888589'],[.06,'#565457'],[.17,'#b7b3b5'],
      [.28,'#9e999a'],[.45,'#5c5757'],[.65,'#585354'],[.73,'#a5a0a0'],[.89,'#787679'],
      [.955,'#b0afb2'],[.984,'#ecebef'],[1,'#544f52']
    ]:[
      [0,'#080809'],[.009,'#5e5a5a'],[.023,'#a9a3a4'],[.05,'#373638'],[.10,'#0a0a0d'],[.225,'#49484a'],
      [.32,'#302d2e'],[.44,'#161515'],[.575,'#100e0e'],[.63,'#383638'],[.74,'#171518'],
      [.89,'#383639'],[.96,'#171617'],[.987,'#767072'],[1,'#09090b']
    ];
    if(middle>.13 && middle<.87) {
      const shades=core?['#862301','#c83b00','#ff9e16','#ff6500','#a32c00','#ff8d10']:bright?
        ['#827d7d','#d6d1d1','#f4eff0','#a19c9b','#413d3f','#827d7e']:
        ['#241f1f','#6f6967','#9c9692','#454043','#0e0c0d','#363336'];
      for(let i=0;i<6;i++)stops.push([middle+[-.074,-.043,-.025,-.011,.025,.053][i],shades[i]]);
    }
    band(front,t,linear(x0,0,x1,0,stops));
    g.save();g.clip();
    g.globalAlpha=core?.18:.43;
    g.translate(400,baseY);g.rotate(pi/2);
    g.drawImage(grain('brush'),-330,-360,660,720);g.restore();
    if(core){
      for(let i=0;i<38;i++){
        const x=x0+random()*(x1-x0);
        const p=front.find(([u])=>u<=x);
        if(!p||p[0]===x0)continue;
        if(Math.abs(p[0]-x)>8)continue;
        line([[x,p[1]+3],[x,p[1]+t-3]],i%2?'#ffca4766':'#57120377',random()*4);
      }
      for(const [y,color,width] of [[3,'#ffed9a',1],[7,'#ff8300',1],[t-13,'#ff7a00',2],[t-5,'#ffb736',1.8],[t-1,'#ff5800',2]])line(lower(front,y),color,width);
    }else{
      for(let i=0;i<9;i++)line(lower(front,i+2),'rgba(0,0,0,'+(.15-i*.014)+')',1.3);
      line(lower(front,t-1),'#0007',2);
      line(lower(front,t-.4),'#dfd2c572',.9);
      line(lower(front,2),'#fffc',.9);
    }
    line(front,core?'#ffeca4':'#fafaff',2);
  }
  function star(radius,count=6,a=-pi/2) {
    return Array.from({length:count},(_,i)=>[cos(tau*i/count+a)*radius,sin(tau*i/count+a)*radius]);
  }
  function screw(x,y) {
    g.save();g.translate(x,y);
    const m=linear(-14,-12,14,16,[[0,'#100f14'],[.22,'#8f8987'],[.5,'#ffeedf'],[.8,'#6b6662'],[1,'#130f10']]);
    circle(0,0,20.6,'#100f10','#fff9',1.3);circle(0,0,17.4,m,'#000',1.8);
    circle(0,0,14,'#7d6a6133','#fff8',.7);
    const starPoints=star(10,12).map(([a,b],i)=>i%2?[a*.61,b*.61]:[a,b]);
    g.lineJoin='round';poly(starPoints,'#060507','#282320',2);g.restore();
  }
  function mark() {
    g.save();g.rotate(-home);
    const outer=star(99),inner=star(57);
    const blend=([x,y],[a,b],k)=>[x*(1-k)+a*k,y*(1-k)+b*k];
    for (let i=0;i<6;i++) {
      const n=(i+1)%6;
      const shape=[blend(outer[i],outer[n],.024),blend(outer[n],outer[i],.024),
        blend(inner[n],inner[i],.036),blend(inner[i],inner[n],.036)];
      const grad=linear(...outer[i],...outer[n],bright?[[0,'#101012'],[.6,'#222225'],[1,'#08080b']]:
        [[0,'#aeaaab'],[.36,'#fffefd'],[1,'#dcd9d8']]);
      poly(shape,grad,bright?'#040404':'#000',1.8);
    }
    poly(star(31),linear(-30,0,30,0,[[0,'#ff5300'],[.5,'#ff7d08'],[1,'#ff4d00']]),'#ff781a',1);
    g.restore();
  }
  function lid() {
    const h=0,t=54;
    rim(201,36,h,t);
    deck(h,()=>{
      const metal=linear(-213,0,212,0,bright?
        [[0,'#fafbfe'],[.09,'#bdbec3'],[.22,'#e9eaee'],[.4,'#a6a7ac'],[.62,'#d4d5d9'],[.81,'#fff'],[1,'#aeaeb4']]:
        [[0,'#737377'],[.09,'#292a2d'],[.22,'#4d4e51'],[.38,'#161719'],[.65,'#242427'],[.86,'#565658'],[1,'#232326']]);
      rect(-201,-201,402,402,36,metal,'#fffd',1.8);
      g.save();g.clip();g.globalAlpha=.78;
      g.rotate(pi/2);g.drawImage(grain('brush'),-201,-201,402,402);g.restore();
      g.save();g.clip();glow(117,139,145,220,bright?'#ffffff83':'#ffffff38');g.restore();
      rect(-196,-196,392,392,32,null,'#ffffff55',1);
      mark();
      for(let x of [-169,169])for(let z of [-169,169])screw(x,z);
    });
    const edge=outline(201,201,36,h).front;
    line(edge,'#ffffffdd',2.3);
    line(lower(edge,t),'#ff7000aa',1);
    for(const side of [-1,1])face(side*201,0,side,0,0,()=>{
      for(let i=-6;i<=2;i++)rect(i*12,16,6.8,23,2,'#08070a','#d8cbc984',.85);
      glow(58,27,22,17,'#ff4100');
      rect(50,21,16,12,5,'#ff6b00','#ff6d00',2);
      rect(52,22,12,9,4,'#fff','#ffc86c',1.5);
    });
  }
  function board() {
    seed=8723;
    const r=34,h=0,t=68;
    rim(182,r,h,t,true);
    for (const [nx,nz] of [[1,0],[0,1],[-1,0],[0,-1]])face(nx*182,nz*182,nx,nz,h,()=>{
      rect(-142,8,284,49,2,'#a52d0055','#ffae36',1);
      for(let i=-140;i<140;i+=16){
        const k=random()*40;
        rect(i,9,random()*11+2,k,1,'#520e0055','#ff9d2655',1.2);
      }
      for (const x of [-115,108]){
        rect(x,3,16,61,1,'#ffac1844','#ffab29',1.2);
        rect(x+4,6,4,55,1,'#80240089');
      }
      for (const x of [-56,56]){
        glow(x,39,89,25,'#ff3c00');
        glow(x,39,79,14,'#ffc400');
        rect(x-37,36,74,6,2,'#ffb000');
        rect(x-33,37,66,3,1.5,'#ffffc7');
        glow(x-12,56,50,15,'#ffa400ce');
      }
    });
    deck(h,()=>{
      rect(-182,-182,364,364,r,'#de4400','#ffb425',3);
      rect(-177,-177,354,354,30,'#892100','#ffec94',1.8);
      rect(-169,-169,338,338,24,'#5d1901','#ff7a00',3.2);
      rect(-161,-161,322,322,19,'#311207','#ffa020',1.5);
      for(let i=0;i<4;i++) {
        g.rotate(pi/2);
        for(let j=0;j<28;j++){
          const x=-126+9*j,y=95+random()*54;
          const bend=x*.59;
          line([[x,y],[x,Math.max(84,y-12)],[bend,68],[bend,50]],j%4?'#ed6500':'#ffb955',random()*1.5+.5);
          circle(x,y,2.25,'#ff8200','#ffb229',.6);circle(x,y,1.12,'#441302');
        }
        for(let j=0;j<13;j++){
          const x=-135+j*21, y=96+random()*52;
          rect(x,y,15,random()*12+4,1,'#491700','#ff8500',1);
          rect(x,y,2,5,0,'#ffc568');
        }
        rect(-139,101,40,35,4,'#401808','#ff9c13',1.6);
        rect(-133,107,28,22,2,'#140c05','#d35500',1);
        line([[-153,96],[-153,143],[-142,152],[-87,152]],'#ff9d22',2);
        for(let j=0;j<26;j++)rect(-50+j*4,49,1.8,10,0,'#ffbf45');
      }
      glow(0,40,170,184,'#ff5c0066');
      g.save();g.translate(67,67);g.scale(.86,.86);
      for(let n=0;n<4;n++){
        g.rotate(pi/2);
        for(let j=0;j<23;j++)rect(-55+j*5,54,2.2,15,0,'#ffaf33');
      }
      for(const [size,fill,border] of [[62,'#501000','#ff9e38'],[52,'#2c1305','#fd7301'],[44,'#a33a00','#ffc425']])
        rect(-size,-size,2*size,2*size,3,fill,border,2);
      glow(0,0,76,76,'#ff9300');
      rect(-41,-41,82,82,3,null,'#fff8a4',1.4);g.restore();
      for(let n=0;n<4;n++){
        g.rotate(pi/2);
        glow(0,162,158,24,'#ff9200ca');
        rect(-73,163,146,3,1,'#ffec8c');
      }
    });
    const f=outline(182,182,r,h).front;
    line(f,'#fffcbb',2.5);
    line(lower(f,4),'#ff6800',3);
    for (let i=0;i<f.length;i+=4) {
      const [x,y]=f[i];line([[x,y+4],[x,y+t-1]],i%8?'#fb4d0088':'#ffdf7866',1+random()*4);
    }
  }
  function base(){
    rim(200,36,0,55);
    for(const n of [-1,1])face(n*200,0,n,0,0,()=>{
      rect(-71,18,53,17,7,'#080609','#c6bfc0',1);
      rect(-67,22,45,9,4,'#161314','#988c86',1.3);
      rect(-61,25,33,2,1,'#888487');
      rect(8,15,66,23,6,'#0a0705','#9c918a',1);
      for(const x of [19,33,47,61])circle(x,26,2.1,'#ffbd32');
      circle(-92,27,1.8,'#030204','#fff7',.7);
    });
    deck(0,()=>{
      rect(-200,-200,400,400,36,bright?'#b4b1b3':'#514d50','#f2eff0',1.9);
      rect(-190,-190,380,380,30,'#141114','#100f11',2);
      glow(5,18,222,237,'#ff7100');
      for(const x of [-168,168])for(const z of [-168,168])screw(x,z);
    });
    const ys=Array.from({length:17},(_,i)=>(i-8)*20).sort((a,b)=>(a-b)*s);
    for(const x of ys){
      const length=Math.abs(x)>136?134:181;
      const h=39;
      const {front}=outline(6.6,length,3,h,x,0);
      band(front,h,linear(0,baseY-34,0,baseY+108,[[0,'#050305'],[.5,'#35211a'],[1,'#0e0b0d']]),'#251d1c');
      deck(h,()=>{
        const finish=linear(x,-length,x,length,[[0,'#3a393c'],[.16,'#e3c7af'],[.33,'#89401c'],[.57,'#983500'],[.76,'#ffa343'],[.97,'#635957'],[1,'#d4d3d4']]);
        rect(x-6.6,-length,13.2,2*length,3,finish,'#16120f',1);
        rect(x-4.7,-length+2,9.4,2*length-4,2,'#171415b3');
      });
      line(front,'#dbcdc6',.9);
      if (c>0)line([point(x-5,length,h-2),point(x-5,length,1)],'#bbb5ba80',1);
    }
    g.save();g.globalCompositeOperation='screen';glow(400,baseY-28,188,88,'#ff660063');g.restore();
  }
  // Cache projected layers for the idle animation. Dragging changes the projection.
  const layers=[base,board,lid].map(draw=>({image:document.createElement('canvas'),draw}));
  let res=1,dirty=true,expanded=1,target=1,time=0,last=0,raf=0,visible=true;
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let paused=motion.matches,drag=null;
  function rebuild() {
    c=cos(angle);s=sin(angle);baseY=164;
    bright=document.documentElement.dataset.theme==='light';
    for(const layer of layers){
      layer.image.width=Math.round(800*res);layer.image.height=Math.round(380*res);
      g=layer.image.getContext('2d');
      g.scale(res,res);g.lineJoin='round';layer.draw();
    }
    dirty=false;
  }
  function render(now) {
    raf=0;
    const dt=Math.min(70,now-(last||now));last=now;
    if(!paused && !drag)time+=dt;
    if(dirty)rebuild();
    const speed=motion.matches?1:1-Math.exp(-dt/105);
    expanded+=(target-expanded)*speed;
    if(Math.abs(target-expanded)<.002)expanded=target;
    const wave=sin(time*.00165),open=expanded;
    const bh=419+52*open+wave*2, mh=309-1*open+wave*4, th=254-113*open+wave*7;
    g=ctx;g.setTransform(res,0,0,res,0,0);
    g.clearRect(0,0,800,700);
    glow(400,bh+174,285,54,bright?'#1c121186':'#f44b001a');
    glow(470,bh+165,102,34,'#ff60005d');glow(316,bh+165,87,35,'#ff6c0095');
    glow(400,mh+42,340,244,'#ff5c002e');
    for(const [i,y] of [bh,mh,th].entries()){
      g.drawImage(layers[i].image,0,y-baseY,800,380);
      if (i===0 || i===1) {
        g.save();g.globalCompositeOperation='screen';
        if(i===0)glow(405,bh-14,192,76,'#ff620031');
        else {
          glow(400,mh+118,205,61,'#ff500024');
          glow(246,mh+83,93,37,'#ff830069');
          glow(566,mh+85,115,51,'#ff800062');
        }
        g.restore();
      }
    }
    if(visible&&(!paused||expanded!==target)&&!document.hidden) schedule();
  }
  function schedule(){if(!raf)raf=requestAnimationFrame(render)}
  function resize(){
    const next=Math.max(1,Math.min(2.2,canvas.clientWidth*devicePixelRatio/800*1.33));
    if(next!==res||canvas.width!==Math.round(800*next)){
      res=next;canvas.width=Math.round(800*res);canvas.height=Math.round(700*res);dirty=true;
    }
    schedule();
  }
  function rotate(x){angle=x;dirty=true;schedule()}
  const pause=document.querySelector('#pause'), collapse=document.querySelector('#collapse');
  function showPause() {
    const label=paused?'Play animation':'Pause animation';
    pause.setAttribute('aria-label',label);pause.title=label;pause.dataset.paused=paused;schedule();
  }
  function toggle() {
    target=1-target;collapse.querySelector('span').textContent=target?'Collapse':'Expand';
    document.querySelector('.device').classList.toggle('closed',!target);schedule();
  }
  pause.onclick=()=>{paused=!paused;showPause()};
  collapse.onclick=toggle;
  document.querySelector('#reset').onclick=()=>{rotate(home);if(!target)toggle()};
  canvas.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0)return;
    drag={x:e.clientX,angle};canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove=e=>{if(drag&&e.isPrimary)rotate(drag.angle+(e.clientX-drag.x)/canvas.clientWidth*tau)};
  canvas.onlostpointercapture=()=>{drag=null;schedule()};
  canvas.onkeydown=e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();rotate(angle+(e.key==='ArrowLeft'?-.13:.13))}
    if(e.key==='Home'){e.preventDefault();rotate(home)}
  };
  motion.addEventListener('change',()=>{paused=motion.matches;showPause()});
  new IntersectionObserver(([e])=>{visible=e.isIntersecting;if(visible)schedule()}).observe(canvas);
  document.addEventListener('visibilitychange',schedule);
  window.addEventListener('origen-theme',()=>{dirty=true;schedule()});
  window.addEventListener('resize',resize);resize();showPause();
})();
