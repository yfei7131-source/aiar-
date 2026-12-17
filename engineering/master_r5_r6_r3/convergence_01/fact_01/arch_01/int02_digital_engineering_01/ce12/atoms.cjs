const fs=require("node:fs"),path=require("node:path");
const V=require(path.resolve(process.argv[2],"validate.js"));
let result={checked:0,bad:0,samples:{}};
for(const file of fs.readdirSync(process.argv[3],{recursive:true}).filter(f=>/\.(esch2|epcb2|ecfg)$/.test(f))){
 let d;
 for (const l of fs.readFileSync(path.join(process.argv[3],file),'utf8').split('\n').filter(Boolean)){
  const j=l.indexOf('||'),h=JSON.parse(l.slice(0,j)),s=l.slice(j+2,-1);
  if(!s)continue;
  const t=JSON.parse(s);
  if(h.type==='DOCHEAD'){d=t.docType;continue}
  const r=V.validateFormat(h.type,t,d);
  result.checked++;
  if(!r.valid){result.bad++;result.samples[d+"."+h.type]??=r.errors?.slice(0,2);}
 }
}
console.log(JSON.stringify(result));process.exitCode=result.bad?1:0;
