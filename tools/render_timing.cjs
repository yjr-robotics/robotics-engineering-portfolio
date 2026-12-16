/**
 * Optional renderer for the README. The exercise itself needs only Python.
 * Run from the portfolio root: node tools/render_timing.cjs ./rendered
 * Requires @napi-rs/canvas, Python 3, FFmpeg with palettegen and a CJK font.
 * The timeline is computed directly from the public model. No hardware I/O.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync, spawn } = require('node:child_process');
const { once } = require('node:events');
const { createCanvas, GlobalFonts } = require('@napi-rs/canvas');

const input = execFileSync(process.env.PYTHON || 'python3', ['-B','-c',
  'from examples.arm_hand import trace,HZ,AXES\nimport json\nprint(json.dumps([HZ,AXES,[[f.state,f.cmd.hand,f.cmd.weight,*f.cmd.arm] for f in trace()]]))'],
  {cwd:path.resolve(__dirname,'..'),encoding:'utf8'});
const [hz,axes,rows] = JSON.parse(input);
const available = GlobalFonts.families.map(f => f.family);
function family(...choices) {
  return choices.find(f => available.includes(f));
}
const cjk = family('PingFang SC','Noto Sans CJK SC','Noto Sans SC','Microsoft YaHei','Heiti TC','Arial Unicode MS');
if (!cjk) throw Error('Install a Simplified Chinese font first (e.g. Noto Sans CJK SC).');
const mono = family('Menlo','DejaVu Sans Mono','Consolas','Courier New') || 'monospace';
const states = {
  initial:'初始姿态',take:'接管控制',check:'起姿检查',fold:'折臂',raise:'抬起前臂',
  reach:'伸向预抓位',thumb:'拇指预备',close:'五指闭合',lift:'抬臂',
  carry:'转移',lower:'下移',open:'松手',refold:'折回',clear:'外撤',home:'回位',release:'交还控制'
};
const hands = {open:'张开', ready:'预备',grip:'握紧'};
const labels = ['肩俯仰','肩滚转','肩偏航','肘关节','腕滚转'];
const first = state => rows.findIndex(r => r[0] === state);
const last = state => rows.map(r=>r[0]).lastIndexOf(state);
const hold = first('thumb') - 1, lift = first('lift'), close = first('close');
const pick = ['reach','thumb','close','lift'];
if (hz!==50 || axes.join()!=='shoulder_pitch,shoulder_roll,shoulder_yaw,elbow,wrist_roll'
    || pick.some(s => first(s)<0) || rows.some(r => !states[r[0]] || !hands[r[1]])) {
  throw Error('Check labels against the updated control program');
}
const schemes = {
  light: {
    base:'#f6f8fb', text:'#1f2b3a', sub:'#506176', line:'#d2dce8', grid:'#dce4ec',
    blue:'#0969da', teal:'#047b6d', purple:'#7241c2', band:'#eae4fa', bar:'#70839c',
    lightBlue:'#dcecff', lightTeal:'#daf1ea', pale:'#e6ecf2', white:'#ffffff'
  },
  dark: {
    base:'#101924', text:'#edf3fa', sub:'#b1c3d5', line:'#32465a', grid:'#2c3c4e',
    blue:'#64b4ff', teal:'#45d9bf', purple:'#c29dff', band:'#29223f', bar:'#8da7c1',
    lightBlue:'#17304b', lightTeal:'#123832', pale:'#203044', white:'#0e1420'
  }
};

function layout(type, mode, narrow) {
  const full=type==='cycle', c=schemes[mode], factor=narrow?2:1.5;
  const w=narrow?360:760, h=narrow?(full?320:300):(full?296:258);
  const canvas=createCanvas(w*factor,h*factor),ctx=canvas.getContext('2d');
  ctx.scale(factor,factor);
  const pad=narrow?13:22, l=narrow?24:34, r=narrow?w-17:491;
  const top=narrow?78:79, bottom=full?(narrow?154:168):(narrow?161:176);
  const start=full?0:first('reach')-1, end=full?rows.length-1:last('lift');
  const x=t=>l+(t-start)*(r-l)/(end-start), y=v=>bottom-v*(bottom-top);
  const small=narrow?12:13, medium=narrow?13:14.5;
  function text(s,px,py,color=c.text,size=medium,align='left',bold=false,digits=false) {
    ctx.font=(bold?'600 ':'400 ')+size+'px "'+(digits?mono:cjk)+'"';
    ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=color;
    if(px-ctx.measureText(s).width*(align==='right'?1:align==='center'?.5:0)<-1 ||
       px+ctx.measureText(s).width*(align==='right'?0:align==='center'?.5:1)>w+1)
      throw Error('Label overflow: '+s);
    ctx.fillText(s,px,py);
  }
  function rect(px,py,width,height,fill,radius=0) {
    ctx.fillStyle=fill;
    if (!radius) {ctx.fillRect(px,py,width,height);return}
    ctx.beginPath();ctx.roundRect(px,py,width,height,radius);ctx.fill();
  }
  function line(x1,y1,x2,y2,color,width=1,dash=[]) {
    ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=width;ctx.setLineDash(dash);
    ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();ctx.setLineDash([]);
  }
  function point(px,py,color,square=false) {
    if(square) {rect(px-5,py-5,10,10,c.base,2); rect(px-3.4,py-3.4,6.8,6.8,color,1);return}
    for (const [radius,fill] of [[5.3,c.base],[3.7,color]]) {
      ctx.beginPath();ctx.fillStyle=fill;ctx.arc(px,py,radius,0,2*Math.PI);ctx.fill();
    }
  }
  const channelColor=i=>i===0?c.blue:i===3?c.teal:c.bar;
  function curve(col, map, tick, ink, dashed) {
    function stroke(until,alpha) {
      ctx.globalAlpha=alpha;ctx.strokeStyle=ink;ctx.lineWidth=2.45;
      ctx.lineJoin='round';ctx.lineCap='round';ctx.setLineDash(dashed?[5,4]:[]);
      ctx.beginPath();ctx.moveTo(x(start),map(rows[start][col]));
      for(let i=start+1;i<=until;i++)ctx.lineTo(x(i),map(rows[i][col]));
      ctx.stroke();ctx.setLineDash([]);ctx.lineCap='butt';ctx.globalAlpha=1;
    }
    stroke(end,0.39);stroke(tick,1);
  }
  const times=full?(narrow?[0,4,8,12,14]:[0,2,4,6,8,10,12,14]):[start/hz,hold/hz,close/hz,lift/hz,end/hz];
  function paint(tick) {
    const [state,hand,weight,...arm]=rows[tick];
    const frozen=tick>=hold && tick<lift;
    const isMove=['fold','raise','reach','lift','carry','lower','refold','clear','home'].includes(state);
    const ink = frozen?c.purple:isMove?c.blue:c.teal;
    const mark=x(tick), mid=x((hold+lift-1)/2);
    rect(0,0,w,h,c.base);
    text(states[state],pad,24,c.text,narrow?17:19,'left',true);
    const action=isMove?'五轴插值':'五轴保持';
    text(action,narrow?108:153,24,ink,narrow?14:15,'left',true);
    if(!narrow)text('手型指令  '+hands[hand],275,24,c.text,15);
    if(!narrow)text('权重  '+weight.toFixed(2),419,24,c.purple,14);
    text(full?'合成指令':'合成指令 · 0.5×',w-(narrow?90:116),24,c.sub,small,'right');
    text((tick/hz).toFixed(2)+' s',w-pad,24,c.text,narrow?13.5:17,'right',true,true);
    line(pad,43,w-pad,43,c.line);
    // Distinct line styles and point shapes preserve meaning without color.
    line(l,61,l+19,61,c.blue,2.5);
    text('肩俯仰',l+24,61,c.blue,small);
    line(l+82,61,l+101,61,c.teal,2.5,[5,3]);
    text('肘关节',l+107,61,c.teal,small);
    text('归一化目标',r,61,c.sub,small,'right');
    rect(x(hold),top,x(lift-1)-x(hold),bottom-top,c.band);
    for(const val of [0,.5,1]){
      line(l,y(val),r,y(val),c.grid,1,val===.5?[3,4]:[]);
      if(val!==.5)text(val.toString(),l-8,y(val),c.sub,small-1,'right',false,true);
    }
    for(const t of times){
      const tx=x(t*hz);
      line(tx,top,tx,bottom,c.grid,1,[3,4]);
      const label=full?t.toString():t.toFixed(2);
      text(label+(t===times[times.length-1]?'s':''),tx-(t===times[times.length-1]?5:0),bottom+14,c.sub,small-1,'center',false,true);
    }
    const lane = bottom+30;
    const mapWeight=v=>lane+46-16*v;
    curve(3,y,tick,c.blue,false);curve(6,y,tick,c.teal,true);
    if(full) {
      let i=0;
      while(i<=end){
        const hnd=rows[i][1];let j=i+1;
        while(j<=end&&rows[j][1]===hnd)j++;
        const a=x(i),b=x(Math.min(end,j)),active=hand===hnd && tick>=i && tick<j;
        const [solid,tint]=hnd==='grip'?[c.teal,c.lightTeal]:hnd==='ready'?[c.purple,c.band]:[c.blue,c.lightBlue];
        rect(a,lane,b-a,21,active?solid:tint);
        if(b-a>12)text(b-a>30?hands[hnd]:'预',(a+b)/2,lane+10,active?c.white:solid,small,'center',true);
        i=j;
      }
      curve(2,mapWeight,tick,c.purple,false);
      text('权重',x(end*.50),mapWeight(.1),c.purple,small,'center');
    } else {
      for(const code of pick){
        const a=x(first(code)-1),b=x(last(code));
        const active=state===code, tone=code==='thumb'||code==='close'?c.purple:c.blue;
        rect(a+1,lane,b-a-2,24,active?tone:code==='thumb'||code==='close'?c.band:c.lightBlue,4);
        text(code,(a+b)/2,lane+11.5,active?c.white:tone,small,'center',true,true);
      }
    }
    line(mark,top-3,mark,bottom+2,c.text,1.35);
    point(mark,y(arm[0]),c.blue);point(mark,y(arm[3]),c.teal,true);
    if(full)point(mark,mapWeight(weight),c.purple);
    if(!full) {
      const half=narrow?39:46;
      rect(mid-half,y(.54)-10,2*half,20,c.band,2);
      const span=((lift-1-hold)/hz).toFixed(2);
      text('保持 '+span+' s',mid,y(.54),c.purple,small,'center',true);
    }
    // Targets shown here are the same five columns used by the offline trace.
    if(!narrow) {
      const side=541, right=w-pad;
      line(side-24,60,side-24,h-22,c.line);
      text('五轴目标',side,63,c.text,medium,'left',true);
      text('#'+String(tick).padStart(3,'0'),right,63,c.sub,medium,'right',false,true);
      arm.forEach((v,i)=>{
        const row=95+i*(full?41:32);
        const color=channelColor(i);
        text(labels[i],side,row,i===0||i===3?color:c.sub,medium);
        rect(side+57,row-2.5,80,5,c.grid,2);
        rect(side+57,row-2.5,80*v,5,color,2);
        text(v.toFixed(3),right,row,c.text,14,'right',false,true);
      });
    } else {
      const y1=full?lane+63:lane+43;
      text('手型  '+hands[hand],pad,y1,c.teal,medium,'left',true);
      text('权重  '+weight.toFixed(2),w/2,y1,c.purple,medium,'center');
      text('#'+String(tick).padStart(3,'0'),w-pad,y1,c.sub,medium,'right',false,true);
      line(pad,y1+15,w-pad,y1+15,c.line);
      arm.forEach((v,i)=>{
        const pos=pad+(w-2*pad)*(i+.5)/5;
        text(labels[i],pos,y1+31,i===0||i===3?channelColor(i):c.sub,small,'center');
        text(v.toFixed(3),pos,y1+50,c.text,medium,'center',false,true);
      });
    }
    return canvas;
  }
  return {paint,start,end};
}


async function encode(scene, type, file) {
  // 210 samples in the close-up. Sample the 14 s overview less densely.
  const focus=type==='pick';
  const fps=focus?25:10, frames=[];
  for(let i=scene.start+1;i<=scene.end;i+=focus?1:5)frames.push(i);
  if(!focus){frames[0]=0;frames[frames.length-1]=scene.end}
  const png=tick=>scene.paint(tick).toBuffer('image/png');
  fs.writeFileSync(file+'.png',png(close));
  const filter='[0:v]split[a][b];[a]palettegen=max_colors=192:reserve_transparent=1[p];[b][p]paletteuse=dither=none:diff_mode=rectangle';
  const enc=spawn('ffmpeg',['-v','error','-f','image2pipe','-vcodec','png','-framerate',String(fps),
    '-i','pipe:0','-filter_complex',filter,'-map_metadata','-1','-loop','0','-f','gif','-n',file+'.gif'],
    {stdio:['pipe','ignore','inherit']});
  const done=once(enc,'close');
  enc.stdin.on('error',err=>{if(err.code!=='EPIPE')throw err});
  for (const i of frames) {
    if(!enc.stdin.write(png(i)))await once(enc.stdin,'drain');
  }
  enc.stdin.end();
  const [code]=await done;
  if (code!==0) throw Error('FFmpeg failed for '+file);
  console.log(path.basename(file),frames.length,'frames',fs.statSync(file+'.gif').size,'bytes');
}
async function main(){
  if(!process.argv[2])throw Error('Specify a new output directory');
  const dir=path.resolve(process.argv[2]);
  fs.mkdirSync(dir,{recursive:true});
  for (const type of ['pick','cycle']) for(const mode of Object.keys(schemes)) for (const narrow of [false,true]){
    const scene=layout(type,mode,narrow);
    const base=path.join(dir,type+'-'+mode+'-'+(narrow?'small':'wide'));
    if (process.argv.includes('--stills')) {
      for (const tick of (type==='pick'?[151,226,261,301,360]:[25,261,451,700])) {
        fs.writeFileSync(base+'-'+tick+'.png',scene.paint(tick).toBuffer('image/png'));
      }
    } else {
      if(fs.existsSync(base+'.gif') || fs.existsSync(base+'.png'))throw Error('Output already exists: '+base);
      await encode(scene,type,base);
    }
  }
}
main().catch(e=>{console.error(e);process.exitCode=1});

