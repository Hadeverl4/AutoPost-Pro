// Deterministic, explainable on-page SEO review. Not a platform ranking signal.
(function(root){
'use strict';
const RULES={
 youtube:{label:'YouTube',max:5000,titleMax:100,ideal:[100,1600],title:true,hashtags:[0,3]},
 tiktok:{label:'TikTok',max:2200,ideal:[40,600],hashtags:[1,5]},
 facebook:{label:'Facebook',max:2200,ideal:[60,1200],hashtags:[0,4]},
 instagram:{label:'Instagram',max:2200,ideal:[80,1300],hashtags:[2,8]},
 x:{label:'X',max:280,ideal:[30,245],hashtags:[0,2]},
 threads:{label:'Threads',max:500,ideal:[40,420],hashtags:[0,2]}
};
const normalize=s=>String(s||'').toLocaleLowerCase().normalize('NFC').replace(/\s+/g,' ').trim();
const escape=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
// Whole words only (NFC, case-insensitive): the keyword "ai" must not match inside "mai".
const phrase=word=>new RegExp('(?<![\\p{L}\\p{N}_])'+escape(normalize(word))+'(?![\\p{L}\\p{N}_])','gu');
function includesPhrase(text,word){const w=normalize(word);if(!w)return false;return phrase(w).test(normalize(text));}
function countPhrase(text,word){const w=normalize(word);return w?(normalize(text).match(phrase(w))||[]).length:0;}
// One keyword parser for the editor and the approval step: comma, semicolon or new line; unique; at most 30.
function parseKeywords(raw){const seen=new Set();return String(raw||'').split(/[,;\n]/).map(item=>item.trim()).filter(item=>{const key=normalize(item);if(!key||seen.has(key))return false;seen.add(key);return true;}).slice(0,30);}
function assess(platform,fields,keywords=[]){
 const config=RULES[platform];if(!config)return null;
 const title=String(fields.title||'').trim(),description=String(fields.description||'').trim();
 const combined=[title,description].filter(Boolean).join(' ');
 const tags=description.match(/#[\p{L}\p{N}_]+/gu)||[];
 const words=description.split(/\s+/).filter(Boolean);
 const primary=String(keywords[0]||'').trim();
 const checks=[];
 const add=(id,label,max,passed,advice,earned=passed?max:0)=>checks.push({id,label,max,earned,passed,advice});
 add('content','Có nội dung mô tả',20,description.length>0,'Bổ sung mô tả cho nền tảng này.');
 const validLength=description.length>0&&description.length<=config.max;
 add('length','Độ dài hợp lệ',15,validLength,'Rút ngắn mô tả để không vượt ngưỡng kiểm tra.');
 const inIdeal=description.length>=config.ideal[0]&&description.length<=config.ideal[1];
 add('readability','Độ dài khuyến nghị nội bộ',10,inIdeal,'Điều chỉnh độ dài mô tả để dễ đọc hơn (không phải giới hạn chính thức).');
 if(config.title) {
  add('title','Tiêu đề có nội dung, tối đa '+config.titleMax+' ký tự',15,title.length>0&&title.length<=config.titleMax,title.length>config.titleMax?'Rút gọn tiêu đề xuống tối đa '+config.titleMax+' ký tự.':'Nhập tiêu đề YouTube.');
  add('title_keyword','Từ khóa chính trong tiêu đề',15,primary?includesPhrase(title,primary):null,primary?'Đặt từ khóa chính một cách tự nhiên vào tiêu đề.':'Nhập từ khóa mục tiêu để chấm tiêu chí này.');
 } else {
  add('opening','Câu mở đầu rõ ràng',15,words.length>=6,'Viết câu mở đầu nêu rõ nội dung video.');
  add('keyword_beginning','Từ khóa trong phần đầu mô tả',15,primary?includesPhrase(description.slice(0,180),primary):null,primary?'Đưa từ khóa chính gần đầu mô tả khi phù hợp.':'Nhập từ khóa mục tiêu để chấm tiêu chí này.');
 }
 const wanted=[...new Set(keywords.map(normalize).filter(Boolean))];
 const matched=wanted.filter(k=>includesPhrase(combined,k));
 add('keyword_coverage','Độ phủ từ khóa mục tiêu',15,wanted.length?matched.length===wanted.length:null,wanted.length?'Bổ sung các từ khóa còn thiếu một cách tự nhiên: '+wanted.filter(k=>!matched.includes(k)).join(', '):'Nhập từ khóa mục tiêu để đánh giá độ phủ.',wanted.length?15*matched.length/wanted.length:0);
 const tagsValid=tags.length>=config.hashtags[0]&&tags.length<=config.hashtags[1];
 add('hashtags','Hashtag phù hợp số lượng',5,tagsValid,'Rà lại số hashtag; tránh dùng quá nhiều.');
 // Stuffing: the main keyword at least 3 times and over 15% of all words. One or two natural uses never count.
 const occurrences=primary?countPhrase(combined,primary):0;
 const totalWords=combined.split(/\s+/).filter(Boolean).length,keywordWords=normalize(primary).split(' ').filter(Boolean).length;
 const stuffed=occurrences>=3&&occurrences*keywordWords/Math.max(1,totalWords)>0.15;
 add('stuffing','Không lặp từ khóa quá mức',5,primary?!stuffed:null,'Giảm lặp từ khóa chính, ưu tiên câu tự nhiên.');
 const possible=checks.filter(c=>c.passed!==null);
 const max=possible.reduce((sum,c)=>sum+c.max,0);
 const earned=possible.reduce((sum,c)=>sum+c.earned,0);
 const score=max?Math.round(earned/max*100):0;
 const band=score<50?'poor':score<75?'moderate':'good';
 return {platform,label:config.label,score,band,checks,coverage:matched.length,keywords:wanted.length,unrated:checks.filter(c=>c.passed===null).map(c=>c.id),disclaimer:'Thang đo heuristic nội bộ, không phải điểm SEO hay dự báo thứ hạng do nền tảng cung cấp.'};
}
const api={assess,RULES,parseKeywords};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
root.AutoPostSEO=api;
})(typeof window!=='undefined'?window:globalThis);
