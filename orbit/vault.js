// One optional sealed investigation and the preceding encrypted save. No key, owner, release name, or source data
// is persisted outside the encrypted payload. Reopen explicitly on each visit.
import {restore} from './ledger.js';

const STORAGE = 'constellation/local-v1';
const FORMAT = 'constellation/sealed-v1';
export const MAX_ARCHIVE = 24 * 1024 * 1024;
const encode = text => new TextEncoder().encode(text);
const random = n => crypto.getRandomValues(new Uint8Array(n));
function b64(bytes) {
  let text='';
  for(let i=0;i<bytes.length;i+=8192) text+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(text);
}
function bytes(text) {
  const data = Uint8Array.from(atob(text), ch => ch.charCodeAt(0));
  if (b64(data) !== text) throw new Error('badArchive');
  return data;
}
async function keyFor(secret, salt) {
  if (!globalThis.crypto?.subtle) throw new Error('unsupported');
  if (typeof secret !== 'string' || secret.trim().length < 12 || secret.length > 512) throw new Error('short');
  const key=await crypto.subtle.importKey('raw',encode(secret),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',iterations:600000,salt},
    key,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
}
const algorithm = iv => ({name:'AES-GCM', iv, additionalData:encode(FORMAT)});

export async function seal(state, secret) {
  const clear = encode(JSON.stringify(restore(state)));
  if (clear.length > 16*1024*1024) throw new Error('tooLarge');
  const salt = random(16), iv = random(12);
  const key = await keyFor(secret,salt);
  const cipher = await crypto.subtle.encrypt(algorithm(iv),key,clear);
  return JSON.stringify({format:FORMAT, salt:b64(salt), iv:b64(iv), data:b64(new Uint8Array(cipher))});
}

export async function openBackup(text, secret) {
  try {
    if (typeof text !== 'string' || text.length > MAX_ARCHIVE) throw new Error();
    const item = JSON.parse(text);
    if (item.format !== FORMAT || Object.keys(item).length !== 4) throw new Error();
    const salt = bytes(item.salt), iv = bytes(item.iv);
    if (salt.length !== 16 || iv.length !== 12) throw new Error();
    const key = await keyFor(secret,salt);
    const clear = await crypto.subtle.decrypt(algorithm(iv), key, bytes(item.data));
    return restore(JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(clear)));
  } catch (error) {
    if (['unsupported','short'].includes(error.message)) throw error;
    throw new Error('badArchive');
  }
}

function database() {
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open(STORAGE,1);
    request.onupgradeneeded=()=>request.result.createObjectStore('copy');
    request.onsuccess=()=>resolve(request.result);
    request.onerror=()=>reject(new Error('storage'));
  });
}

// Read and compare the version inside the same write transaction. Never let a
// second window or a restored backup silently replace an existing copy.
export async function localCopy(expected, encrypted) {
  const writing=expected !== undefined;
  const db=await database();
  try {
    return await new Promise((resolve,reject)=>{
      const tx=db.transaction('copy',writing?'readwrite':'readonly');
      const store=tx.objectStore('copy');
      const request=store.get('review');
      let result=null, mismatch=false;
      request.onsuccess=()=>{
        result=request.result ?? null;
        if (!writing) return;
        if ((result?.version ?? null) !== expected) {
          mismatch=true;
          tx.abort();
          return;
        }
        if (encrypted===null) {
          store.delete('review');
          result=null;
        } else {
          result={version:b64(random(16)), encrypted, previous:result?.encrypted??null};
          store.put(result,'review');
        }
      };
      tx.oncomplete=()=>resolve(result);
      tx.onabort=()=>reject(new Error(mismatch?'conflict':'storage'));
    });
  } finally {
    db.close();
  }
}
