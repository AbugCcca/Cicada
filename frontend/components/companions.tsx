'use client';
import {createContext,useContext,useEffect,useRef,useState,ReactNode} from 'react';
import {Check,ChevronRight,Heart,Pause,Play,Sparkles,X} from 'lucide-react';
import {patch} from '@/lib/api';
import type {CompanionId,Profile,View} from '@/lib/types';
import {Button,ErrorNotice} from './ui';

export const companions=[
 {id:'leaf' as const,name:'青芽',english:'Sprig',description:'一片会陪你聊天的小叶子',color:'mint',image:'/companions/leaf.png'},
 {id:'gecko' as const,name:'小青',english:'Pebble',description:'有着卷卷尾巴的小蜥蜴',color:'lilac',image:'/companions/gecko.png'},
 {id:'star' as const,name:'桃桃',english:'Coral',description:'从海里游来的柔软小海星',color:'peach',image:'/companions/star.png'},
];
export const companionFor=(id?:string|null)=>companions.find(c=>c.id===id)||companions[0];
export type CompanionState='idle'|'listening'|'thinking'|'speaking'|'paused'|'celebrate';
type CompanionContext={selected:CompanionId;chosen:boolean;reduceMotion:boolean;choose:(id:CompanionId)=>Promise<void>;openChooser:()=>void;setMotion:(value:boolean)=>Promise<void>};
const Context=createContext<CompanionContext>({selected:'leaf',chosen:false,reduceMotion:false,choose:async()=>{},openChooser:()=>{},setMotion:async()=>{}});
export const useCompanion=()=>useContext(Context);

export function Dialog({title,onClose,children,className=''}:{title:string;onClose:()=>void;children:ReactNode;className?:string}){
 const element=useRef<HTMLDivElement>(null);const closeRef=useRef(onClose);closeRef.current=onClose;
 useEffect(()=>{const previous=document.activeElement as HTMLElement|null;const overflow=document.body.style.overflow;document.body.style.overflow='hidden';element.current?.focus();const key=(e:KeyboardEvent)=>{if(e.key==='Escape'){e.preventDefault();closeRef.current();}if(e.key==='Tab'){const focusable=[...element.current!.querySelectorAll<HTMLElement>('button:not(:disabled),input,textarea,select,a[href],[tabindex="0"]')].filter(n=>n.getClientRects().length);if(!focusable.length){e.preventDefault();return;}const first=focusable[0],last=focusable.at(-1);if(e.shiftKey&&(document.activeElement===first||document.activeElement===element.current)){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}};document.addEventListener('keydown',key);return()=>{document.body.style.overflow=overflow;document.removeEventListener('keydown',key);previous?.focus();};},[]);
 return <div className="modal-backdrop buddy-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)onClose();}}><div ref={element} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title} className={`modal buddy-dialog ${className}`}><div className="modal-title"><h2>{title}</h2><button type="button" className="icon-button" onClick={onClose} aria-label={`关闭${title}`}><X size={20}/></button></div>{children}</div></div>;
}

export function CompanionProvider({profile,onProfile,children}:{profile:Profile|null;onProfile:(p:Profile)=>void;children:ReactNode}){
 const [chooser,setChooser]=useState(false);const [busy,setBusy]=useState('');const [error,setError]=useState('');
 const selected=companionFor(profile?.companion_id).id;const reduceMotion=!!profile?.reduce_motion;
 async function choose(id:CompanionId){setBusy(id);setError('');try{onProfile(await patch<Profile>('/profile',{companion_id:id}));setChooser(false);}catch(e){setError((e as Error).message);}finally{setBusy('');}}
 async function setMotion(value:boolean){setBusy('motion');setError('');try{onProfile(await patch<Profile>('/profile',{reduce_motion:value}));}catch(e){setError((e as Error).message);}finally{setBusy('');}}
 return <Context.Provider value={{selected,chosen:!!profile?.companion_id,reduceMotion,choose,openChooser:()=>{setError('');setChooser(true);},setMotion}}><div className={`companion-experience ${reduceMotion?'motion-reduced':''}`} data-companion={selected}>{children}{chooser&&<Dialog title="选一位学习伙伴" onClose={()=>setChooser(false)} className="companion-picker"><p>它会陪你读课件、练表达，也会认真听你说。外形随时可换，学习记录一直保留。</p><div className="companion-options">{companions.map(c=><button key={c.id} className={`companion-option ${c.color} ${selected===c.id?'selected':''}`} data-testid={`companion-choice-${c.id}`} aria-pressed={selected===c.id} disabled={!!busy} onClick={()=>void choose(c.id)}><CompanionAvatar id={c.id} size="choice"/><strong>{c.name}<small>{c.english}</small></strong><span>{c.description}</span>{selected===c.id&&<span className="companion-selected"><Check size={12}/>当前伙伴</span>}</button>)}</div><ErrorNotice error={error}/><button type="button" className="motion-toggle" disabled={!!busy} onClick={()=>void setMotion(!reduceMotion)}>{reduceMotion?<Play size={14}/>:<Pause size={14}/>} {reduceMotion?'开启动效':'减少动效'}</button><small className="picker-note">外形不绑定性格、专业职责或口音。你可以按喜欢的样子选择。</small></Dialog>}</div></Context.Provider>;
}

export function CompanionAvatar({id,state='idle',size='medium',interactive=false,label}:{id?:CompanionId|string|null;state?:CompanionState;size?:'tiny'|'small'|'medium'|'large'|'hero'|'choice';interactive?:boolean;label?:string}){
 const {selected}=useCompanion();const c=companionFor(id||selected);const [wave,setWave]=useState(false);const timer=useRef<ReturnType<typeof setTimeout>|null>(null);
 useEffect(()=>()=>{if(timer.current)clearTimeout(timer.current);},[]);
 function greet(){if(timer.current)clearTimeout(timer.current);setWave(true);timer.current=setTimeout(()=>setWave(false),1000);}
 const content=<><span className="companion-glow"/><img src={c.image} alt={label||`${c.name}，${c.description}`} draggable={false}/><span className="companion-ground"/>{state==='thinking'&&<span className="companion-thought"><i/><i/><i/></span>}{state==='speaking'&&<span className="companion-voice"><i/><i/><i/><i/></span>}{wave&&<span className="companion-heart"><Heart size={19} fill="currentColor"/></span>}</>;
 const props={className:`companion-avatar size-${size} ${c.color} state-${state} ${wave?'is-waving':''}`,'data-state':state,'data-avatar':c.id};
 return interactive?<button type="button" {...props} onClick={greet} aria-label={`和${c.name}打个招呼`}>{content}</button>:<span {...props}>{content}</span>;
}

const guidance:Partial<Record<View,string>>={reader:'先看一页，再用自己的话说说。想不通的地方可以问我。',phrases:'不用一次记很多。挑一句适合你的，改成自己的说法。',prepare:'先告诉我这次聊什么，再选两位一起讨论的伙伴。',archive:'挑一个值得改进的小地方，我们再说一次。',profile:'用适合你的节奏来学习。',services:'先准备好服务，再回来一起练习。'};
export function CompanionGuide({view,onHome}:{view:View;onHome:()=>void}){
 const {selected,openChooser}=useCompanion();const c=companionFor(selected);
 return <div className="companion-guide" data-testid="companion-guide"><CompanionAvatar size="tiny"/><div><strong>{c.name}陪你学习</strong><p>{guidance[view]||'慢慢说，我在这里。'}</p></div><button className="text-link" onClick={openChooser}>换伙伴<Sparkles size={13}/></button><button className="guide-home" onClick={onHome} aria-label="返回学习空间"><ChevronRight size={18}/></button></div>;
}
