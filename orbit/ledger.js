// Reviewed activity only. Receipt text and file references are inert labels.
export const LIMIT=1024*1024;
const FORMAT='constellation/investigation-1';
const headers=['author','project','technical_step','evidence'];
const check=(ok,key='invalid')=>{if(!ok) throw Error(key);};
const array=(items,max)=>Array.isArray(items)&&items.length<=max;
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function text(field,max,required=false) {
  check(typeof field==='string' && field.length<=max && !/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]/u.test(field));
  check(!required||field.trim(),'required');
  return field.trim();
}
function stamp(value) {
  check(typeof value==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?Z$/.test(value) &&
    Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,19)===value.slice(0,19),'badTime');
  return new Date(value).toISOString();
}
function fields(value) {
  check(array(value,12),'limit');
  return value.map(s=>text(s,2000)).filter(Boolean);
}
function record(row,i,restoring) {
  check(row && typeof row==='object' && !Array.isArray(row));
  const generated=restoring?row.generated:row.memory_id===undefined;
  check(typeof generated==='boolean');
  const memory_id=generated?'row-'+(i+1):text(row.memory_id,100,true);
  return {memory_id,generated,author:text(row.author,80,true),project:text(row.project??'',200),
    technical_steps:fields(row.technical_steps??[]),evidence:fields(row.evidence??[]),
    observed_at:row.observed_at?stamp(row.observed_at):null};
}
function rows(input,restoring=false) {
  const source=Array.isArray(input)?input:input?.activities??[input];
  check(array(source,100)&&source.length,'limit');
  const value=source.map((r,i)=>record(r,i,restoring));
  check(new Set(value.map(r=>r.memory_id)).size===value.length,'duplicates');
  return value;
}
function csv(input) {
  const data=input.replace(/\r\n?/g,'\n');
  let field='', row=[], quoted=false, closed=false, head;
  const result=[];
  for(let i=0;i<=data.length;i++){
    const c=i===data.length?'\n':data[i];
    if(quoted){
      if(c!=='"') field+=c;
      else if(data[i+1]==='"'){field+='"';i++;}
      else {quoted=false;closed=true;}
    }else if(c===','||c==='\n'){
      if(c==='\n'&&!closed&&!field&&!row.length) continue;
      row.push(field);
      field='';
      closed=false;
      check(row.length<=4,'columns');
      if(c===',') continue;
      check(row.length===4,'columns');
      if(!head) {
        check(headers.every(h=>row.includes(h)),'columns');
        head=row;
      }else{
        const item=Object.fromEntries(row.map((value,index)=>[head[index],value]));
        result.push({author:item.author,project:item.project,technical_steps:[item.technical_step],evidence:[item.evidence]});
        check(result.length<=100,'limit');
      }
      row=[];
    }else if(c==='"') {
      check(!field&&!closed,'columns');
      quoted=true;
    }else{
      check(!closed,'columns');
      field+=c;
    }
  }
  check(!quoted,'columns');
  return result;
}
export function parse(data,extension) {
  check(typeof data==='string' && new TextEncoder().encode(data).length<=LIMIT,'limit');
  const content=data.replace(/^\uFEFF/,'');
  if(extension==='csv')return rows(csv(content));
  check(extension==='json','extension');
  let input;
  try { input=JSON.parse(content); } catch { throw Error('invalid'); }
  return rows(input);
}
export async function read(file) {
  check(file?.size && file.size<=LIMIT,'limit');
  check(/\.(json|csv)$/i.test(file.name),'extension');
  let input;
  try { input=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()); }
  catch { throw Error('encoding'); }
  return parse(input,file.name.split('.').at(-1).toLowerCase());
}

// Anonymous CSV rows have no durable ID. Match identical rows, including
// duplicates, by content. Never transfer a finding by line number alone.
function identity(row) {
  const {memory_id,generated,...content}=row;
  return generated?'line:'+JSON.stringify(content):'record:'+memory_id;
}
export function compare(before,current) {
  const pool=new Map();
  for(const old of before?.rows||[]) {
    const key=identity(old);
    if(!pool.has(key))pool.set(key,[]);
    pool.get(key).push(old);
  }
  const entries=current.rows.map(row=>{
    const old=pool.get(identity(row))?.shift()||null;
    const change=!before?'recorded':!old?'added':row.generated||equal(old,row)?'same':'changed';
    return {row,old,change};
  });
  return {entries,removed:[...pool.values()].flat()};
}

export function create(input, archived=[]) {
  return {format:FORMAT,current:{rows:input,archived,notes:[],opened:new Date().toISOString()},prior:null};
}
export function advance(state,input) {
  const {current}=create(input);
  const prior=state.current;
  const agents=new Set(input.map(row=>row.author));
  current.archived=prior.archived.filter(a=>agents.has(a));
  const notes=new Map(prior.notes.map(n=>[n.id,n]));
  for(const {row,old,change} of compare(prior,current).entries) {
    if(change==='same'&&notes.has(old.memory_id))current.notes.push({...notes.get(old.memory_id),id:row.memory_id});
  }
  return {format:FORMAT,current,prior};
}
function finding(snapshot,id,status,note) {
  check(snapshot.rows.some(row=>row.memory_id===id),'missing');
  check(['reviewed','question','follow'].includes(status));
  return {id,status,note:text(note,1500,true)};
}
export function annotate(state,id,status,body) {
  const item=finding(state.current,id,status,body);
  return {...state,current:{...state.current,notes:[...state.current.notes.filter(n=>n.id!==id),item]}};
}
export function history(state,author) {
  check(state.current.rows.some(row=>row.author===author),'missing');
  const copy=new Set(state.current.archived);
  if(copy.has(author))copy.delete(author);else copy.add(author);
  return {...state,current:{...state.current,archived:[...copy]}};
}
function snapshot(value) {
  const next=rows(value.rows,true);
  const agents=new Set(next.map(r=>r.author));
  check(array(value.archived,100)&&value.archived.every(a=>agents.has(a))&&new Set(value.archived).size===value.archived.length);
  check(array(value.notes,100)&&new Set(value.notes.map(n=>n.id)).size===value.notes.length);
  const result={rows:next,archived:value.archived,notes:value.notes.map(n=>finding(value,n.id,n.status,n.note)),opened:stamp(value.opened)};
  check(equal(result,value));
  return result;
}
export function restore(input) {
  check(input?.format===FORMAT);
  const value={format:FORMAT,current:snapshot(input.current),prior:input.prior?snapshot(input.prior):null};
  check(equal(value,input));
  return value;
}
export function filtered(state,filters={}) {
  const {entries}=compare(state.prior,state.current);
  return entries.filter(({row:r,change})=>
    (!filters.hide||!state.current.archived.includes(r.author)) &&
    (!filters.author||r.author===filters.author) &&
    (filters.project===null||filters.project===undefined||r.project===filters.project) &&
    (!filters.change||change===filters.change) &&
    (!filters.search||[r.memory_id,r.author,r.project,...r.technical_steps,...r.evidence]
      .some(s=>s.toLowerCase().includes(filters.search.trim().toLowerCase()))));
}
export function totals(entries) {
  const agents=new Map(), projects=new Map(), links=new Map();
  for(const {row} of entries) {
    for(const [index,key] of [[agents,row.author],[projects,row.project]]) {
      if (!index.has(key)) index.set(key,[]);
      index.get(key).push(row.memory_id);
    }
    const k=JSON.stringify([row.author,row.project]);
    if(!links.has(k)) links.set(k,{author:row.author,project:row.project,ids:[]});
    links.get(k).ids.push(row.memory_id);
  }
  return {agents,projects,links:[...links.values()]};
}
