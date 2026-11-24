/* Preview-approved editor over real workspace data. No mock records or local target storage. */
(() => {
    'use strict';
    const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
    const copy=value=>JSON.parse(JSON.stringify(value));
    const VIDEO_PAGE_SIZE=24;
    const SAVE_LABELS=['Tiếp: Chọn tài khoản','Tiếp: Chọn lịch','Tiếp: Kiểm tra lịch','Lưu ô chưa nối','Lưu ô đăng','Lưu và xóa dây','Đang lưu…'];
    const pairsOf=rows=>Object.entries(rows).flatMap(([file,list])=>list.map(row=>file+'\n'+row.account_id));
    const stable=(button,text,variants)=>{if(window.AutoPostStableLabel)window.AutoPostStableLabel.set(button,text,variants);else button.textContent=text;return button;};
    const zones=(select,value)=>{if(window.AutoPostTimeZones)window.AutoPostTimeZones.fill(select,value);else{select.add(new Option(value,value));select.value=value;}return select;};
    const day=(start,index,spacing)=>{if(!start)return '';const time=Date.parse(start+'Z')+index*spacing*86400000;if(!Number.isFinite(time)||time>=Date.UTC(10000,0,1))throw new Error('Ngày giờ vượt phạm vi hỗ trợ.');return new Date(time).toISOString().slice(0,16);};
    const shortTime=value=>`${value.slice(8,10)}/${value.slice(5,7)} ${value.slice(11,16)}`;
    const SCHEDULE_BUFFER_MINUTES=15;
    class UploadWorkspaceEditor {
        constructor(host,deps){this.host=host;this.deps=deps;this.draft=null;this.step=0;this.saving=false;this.videoPage=0;this.importMessage='';this.importBusy=false;host.id='upload-workspace-form';host.addEventListener('submit',event=>{event.preventDefault();this.submit();});}
        button(title,callback,cls='btn secondary'){const b=node('button',title,cls);b.type='button';b.onclick=callback;return b;}
        media(info,cls=''){const frame=node('div',undefined,'uw-media '+cls);frame.dataset.mediaFile=info.filename;if(info.thumbnail){const image=node('img');image.decoding='async';image.src=info.thumbnail;image.alt='';frame.append(image);}else if(info.thumbnailState==='loading'){frame.classList.add('is-loading');frame.setAttribute('aria-busy','true');}else frame.append(node('span','▶','uw-media-fallback'));return frame;}
        currentFiles(){return this.deps.state().videos.map(v=>v.filename);}
        /* A video belongs to one route. Videos already in another route are left out of this
           route's library (the rule still holds); the main batch's videos stay pickable. */
        library(state){
            const taken=new Set();
            for(const group of state.groups)if(group.id!=='batch'&&group.id!==this.draft?.id)group.files.forEach(file=>taken.add(file));
            return {videos:state.videos.filter(video=>!taken.has(video.filename)),hidden:state.videos.filter(video=>taken.has(video.filename)).length};
        }
        open(id=null,options={}){
            const state=this.deps.state();if(state.busy)return;
            this.scheduleReference=Date.now();
            this.videoPage=0;this.uploadDraft=null;this.videoAnchor=null;this.schedulePanel=undefined;this.scheduleAccounts={};
            const existing=state.groups.find(g=>g.id===id),files=existing?.files.filter(f=>this.currentFiles().includes(f))||[];
            this.draft={id:id||null,name:existing?.name||'Ô đăng mới',files:copy(files),rows:Object.fromEntries(files.map(file=>[file,copy(state.drafts[file]||[])])),rules:copy(existing?.schedules||[]),normal:new Set(),edges:copy(state.edges),known:new Set(this.currentFiles())};
            this.pendingPlatform=options.edge?options.platform:null;
            this.detaching=options.removePlatform||null;
            if(this.detaching){
                const removed=new Set(state.accounts.filter(account=>account.platform===this.detaching).map(account=>account.id));
                for(const file of files)this.draft.rows[file]=this.draft.rows[file].filter(row=>!removed.has(row.account_id));
                this.draft.edges=this.draft.edges.filter(edge=>edge.group!==id||edge.platform!==this.detaching);
            }
            const ids=[...new Set(Object.values(this.draft.rows).flat().map(r=>r.account_id))];ids.forEach(account=>{if(files.every(file=>this.draft.rows[file].some(r=>r.account_id===account)))this.draft.normal.add(account);});
            for(const platform of Object.keys(state.platforms))this.rule(platform);
            if(options.edge){const old=this.draft.edges.find(e=>e.group===(id||'batch')&&e.platform===options.platform);if(old)Object.assign(old,options.edge);else this.draft.edges.push({group:id||'batch',platform:options.platform,...options.edge});}
            // Save rule: an existing route saves from any step unless it gained posts whose
            // schedule the user has not seen yet (new video or account); a new route walks 1 → 3.
            this.original=existing?new Set(pairsOf(this.draft.rows)):null;this.reviewed=new Set();this.baseline=this.snapshot();
            if(options.account&&files.length){
                for(const file of files){
                    if(!this.draft.rows[file].some(row=>row.account_id===options.account.id))
                        this.draft.rows[file].push(this.makeRow(options.account,file));
                }
                this.draft.normal.add(options.account.id);
            }
            this.step=options.step??0;this.focusPlatform=options.platform||null;this.render();this.deps.mount(this.host,existing?.name||'Tạo ô đăng');
        }
        rule(platform){const d=this.draft,state=this.deps.state();let rule=d.rules.find(r=>r.platform===platform);if(rule)return rule;
            const rows=d.files.flatMap(file=>(d.rows[file]||[]).filter(row=>state.accounts.find(a=>a.id===row.account_id)?.platform===platform).map(row=>({...row,file}))),start=rows[0]?.scheduled_for||state.start;
            let spacing=state.spacing,mode='spread';const sameAccount=rows.filter(r=>r.account_id===rows[0]?.account_id);if(sameAccount.length>1){const difference=(Date.parse(sameAccount[1].scheduled_for+'Z')-Date.parse(sameAccount[0].scheduled_for+'Z'))/86400000;if(Number.isInteger(difference)&&difference>=0&&difference<=365)spacing=difference;}
            if(rows.length&&rows.every(r=>r.scheduled_for===start))mode='sequence';else if(rows.some(r=>r.scheduled_for!==day(start,d.files.indexOf(r.file),spacing)))mode='custom';
            rule={platform,mode,start,spacing,timezone:rows[0]?.timezone||state.timezone};d.rules.push(rule);return rule;
        }
        rowsFor(account){return this.draft.files.filter(file=>(this.draft.rows[file]||[]).some(row=>row.account_id===account));}
        minimumTime(zone){return window.AutoPostMinimumScheduleTime(zone,this.scheduleReference);}
        isPast(row){return Boolean(row?.scheduled_for)&&row.scheduled_for<this.minimumTime(row.timezone);}
        makeRow(account,file){
            const rule=this.rule(account.platform);
            if(!this.rowsFor(account.id).length&&rule.start<this.minimumTime(rule.timezone)){
                rule.start=window.AutoPostMinimumScheduleTime(rule.timezone,Date.now(),SCHEDULE_BUFFER_MINUTES);
            }
            return {...this.deps.makeTarget(account,rule.mode==='sequence'?rule.start:day(rule.start,this.draft.files.indexOf(file),rule.spacing)),timezone:rule.timezone};
        }
        setFiles(files,accounts){
            const draft=this.draft,selected=new Set(files);
            draft.files=files;
            for(const file of Object.keys(draft.rows))if(!selected.has(file))delete draft.rows[file];
            const common=draft.normal.size?(accounts||this.deps.state().accounts).filter(account=>draft.normal.has(account.id)):[];
            for(const file of files)if(!Object.hasOwn(draft.rows,file))draft.rows[file]=common.map(account=>this.makeRow(account,file));
        }
        setAccount(account,checked){const d=this.draft;for(const file of d.files){if(checked){if(!d.rows[file].some(r=>r.account_id===account.id))d.rows[file].push(this.makeRow(account,file));}else d.rows[file]=d.rows[file].filter(r=>r.account_id!==account.id);}checked?d.normal.add(account.id):d.normal.delete(account.id);this.render();}
        recalculate(platform){const rule=this.rule(platform);if(rule.mode==='custom')return;const state=this.deps.state();this.draft.files.forEach((file,index)=>this.draft.rows[file].forEach(row=>{if(state.accounts.find(a=>a.id===row.account_id)?.platform!==platform)return;const date=rule.mode==='sequence'?rule.start:day(rule.start,index,rule.spacing);if(row.scheduled_for!==date||row.timezone!==rule.timezone)Object.assign(row,{scheduled_for:date,timezone:rule.timezone,compatibility_acknowledged:false});}));}
        selectedAccounts(){return [...new Set(Object.values(this.draft.rows).flat().map(r=>r.account_id))];}
        status(text,error=false){const target=this.deps.footer.querySelector('[data-wizard-status]');if(target){target.textContent=text;target.dataset.error=String(error);}}
        validate(step=this.step,allowIncomplete=false){
            const draft=this.draft,selected=this.selectedAccounts();
            if(!draft.name.trim()||!draft.files.length){this.status('Nhập tên ô đăng và chọn ít nhất một video.',true);return false;}
            if(step>0&&this.pendingPlatform){
                const state=this.deps.state();
                if(!state.accounts.some(account=>account.platform===this.pendingPlatform&&selected.includes(account.id))){
                    this.status('Chọn ít nhất một tài khoản '+state.platforms[this.pendingPlatform]+' để lưu dây nối.',true);return false;
                }
            }
            if(step>0&&(selected.length>20||(!selected.length&&!allowIncomplete))){this.status('Chọn từ 1 đến 20 tài khoản.',true);return false;}
            if(step>1){
                const rows=Object.values(draft.rows).flat();
                if(rows.some(row=>this.isPast(row))){
                    this.status('Có lịch đã qua giờ. Chọn lại ngày giờ trong tương lai trước khi lưu.',true);
                    return false;
                }
                if((!allowIncomplete&&draft.files.some(file=>!draft.rows[file].length))||rows.some(row=>!row.scheduled_for||!row.timezone)){
                    this.status('Kiểm tra nơi đăng, ngày giờ và múi giờ của từng video.',true);return false;
                }
                if(draft.rules.some(rule=>!Number.isInteger(Number(rule.spacing))||rule.spacing<0||rule.spacing>365)){
                    this.status('Khoảng cách phải là số nguyên từ 0 đến 365 ngày.',true);return false;
                }
            }
            return true;
        }
        canSaveWithoutAccounts(){return this.step===1&&!this.pendingPlatform&&!this.selectedAccounts().length;}
        snapshot(){const {name,files,rows,rules,edges}=this.draft;return JSON.stringify({name,files,rows,rules,edges});}
        hasChanges(){return Boolean(this.draft&&!this.saving&&this.snapshot()!==this.baseline);}
        newPosts(){return this.original?pairsOf(this.draft.rows).filter(pair=>!this.original.has(pair)&&!this.reviewed.has(pair)):[];}
        canSaveNow(){return Boolean(this.original&&this.step<2&&!this.pendingPlatform&&!this.newPosts().length);}
        cancel(){return window.AutoPostCloseRoute();}
        discard(){this.draft=null;this.uploadDraft=null;}
        async submit(next=false){
            const quick=!next&&this.canSaveNow(),saveUnconnected=!next&&!quick&&this.canSaveWithoutAccounts();
            if(this.saving)return;
            if(quick){if(!this.validate(2,!this.selectedAccounts().length))return;}
            else if(!this.validate(this.step,Boolean(this.detaching||saveUnconnected)))return;
            if(!quick&&this.step<2&&!saveUnconnected){
                // New posts on an existing route go straight to the schedule check.
                if(!next&&this.original&&this.newPosts().length){if(this.step===0&&!this.validate(1))return;this.step=2;}else this.step++;
                this.render();return;
            }
            this.saving=true;this.render();
            try{
                const {id,name,files,rows,rules,edges}=this.draft;
                await this.deps.save({id,name:name.trim(),files:copy(files),rows:copy(rows),schedules:copy(rules),edges:copy(edges)});
                this.deps.close();this.draft=null;
            }catch(error){this.status(error.message,true);}
            finally{this.saving=false;if(this.draft)this.render(false);}
        }
        render(resetStatus=true){
            if(!this.draft)return;const state=this.deps.state(),d=this.draft,focus=document.activeElement?.dataset.uwFocus,exceptionList=this.host.querySelector('.uw-exception-list');this.exceptionScroll=exceptionList?{key:exceptionList.dataset.scrollKey,top:exceptionList.scrollTop}:null;this.host.replaceChildren();
            const steps=node('nav',undefined,'wizard-steps');steps.setAttribute('aria-label','Các bước cấu hình ô đăng');['Video','Tài khoản','Lịch đăng'].forEach((title,index)=>{const b=this.button(`${index+1}. ${title}`,()=>{if(index>this.step&&!this.validate())return;if(index===2&&!this.selectedAccounts().length){this.step=1;}else this.step=index;this.render();});b.classList.toggle('active',this.step===index);b.setAttribute('aria-current',this.step===index?'step':'false');b.disabled=this.saving;steps.append(b);});this.host.append(steps);
            if(this.step===0)this.renderVideos(state);else if(this.step===1)this.renderAccounts(state);else this.renderSchedules(state);
            if(this.step===2)pairsOf(d.rows).forEach(pair=>this.reviewed.add(pair));
            const {message,priorError}=this.renderFooter();
            this.status(!resetStatus&&message?message:this.selectionStatus(),!resetStatus&&priorError);
            this.deps.step?.(this.step);if(focus)[...this.host.querySelectorAll('[data-uw-focus]')].find(n=>n.dataset.uwFocus===focus)?.focus({preventScroll:true});if(this.focusPlatform){const section=[...this.host.querySelectorAll('[data-platform]')].find(n=>n.dataset.platform===this.focusPlatform);if(section)requestAnimationFrame(()=>{if(section.isConnected&&this.host.checkVisibility())section.scrollIntoView({block:'nearest'});});this.focusPlatform=null;}
        }
        renderFooter(){
            const footer=this.deps.footer,prior=footer.querySelector('[data-wizard-status]'),message=prior?.textContent,priorError=prior?.dataset.error==='true';
            footer.replaceChildren();const status=node('div',undefined,'uw-wizard-status');status.dataset.wizardStatus='';status.setAttribute('role','status');footer.append(status);
            const actions=node('div',undefined,'uw-wizard-actions');actions.append(this.button('Hủy',()=>this.cancel()));
            if(this.step)actions.append(this.button('← Quay lại',()=>{this.step--;this.render();}));
            const quick=this.canSaveNow(),forward=this.step===0?'Tiếp: Chọn tài khoản':'Tiếp: Chọn lịch';
            const saveLabel=this.step===2?(this.detaching?'Lưu và xóa dây':'Lưu ô đăng'):quick?'Lưu ô đăng':this.original&&this.newPosts().length?'Tiếp: Kiểm tra lịch':this.step===1&&this.canSaveWithoutAccounts()?'Lưu ô chưa nối':forward;
            if(quick){const next=stable(this.button('',()=>this.submit(true)),forward,SAVE_LABELS);next.dataset.routeNext='';actions.append(next);}
            const save=stable(node('button',undefined,'btn primary'),this.saving?'Đang lưu…':saveLabel,SAVE_LABELS);save.type='submit';save.setAttribute('form',this.host.id);save.dataset.routeSave='';actions.append(save);
            footer.append(actions);this.host.inert=this.saving;actions.querySelectorAll('button').forEach(b=>b.disabled=this.saving);
            return {message,priorError};
        }
        selectionStatus(){const draft=this.draft,fresh=this.step<2?this.newPosts().length:0;return `${draft.files.length} video · ${this.selectedAccounts().length} tài khoản · ${Object.values(draft.rows).reduce((sum,rows)=>sum+rows.length,0)} lượt đăng`+(fresh?` · Có ${fresh} lượt đăng mới, kiểm tra lịch trước khi lưu`:'');}
        renderVideos(state){const d=this.draft,row=node('div',undefined,'name-row'),label=node('label','Tên ô đăng'),name=node('input');name.type='text';name.name='route_name';name.required=true;name.maxLength=80;name.value=d.name;name.oninput=()=>d.name=name.value;label.append(name);
            const upload=this.button('+ Thêm video từ máy',()=>{this.uploadDraft=this.draft;this.deps.upload();});upload.dataset.uwUpload='';upload.disabled=this.importBusy;row.append(label,upload);
            if(this.deps.canOpenFolder?.()){const folder=this.button('Mở thư mục video',()=>this.deps.openFolder());folder.dataset.uwOpenFolder='';folder.title='Mở thư mục uploads. Video chép vào đó sẽ hiện ở đây khi bạn quay lại app.';row.append(folder);}
            this.host.append(row);
            const importStatus=node('p',this.importMessage,'schedule-hint uw-import-status');importStatus.setAttribute('role','status');importStatus.hidden=!this.importMessage;this.host.append(importStatus);
            const library=this.library(state),videos=library.videos;
            const available=videos.map(video=>video.filename);
            const availableSet=new Set(available),count=node('p');
            const selectAll=this.button('Chọn tất cả',()=>{
                const allSelected=available.every(file=>Object.hasOwn(d.rows,file));
                this.setFiles(allSelected?d.files.filter(file=>!availableSet.has(file)):[...new Set([...d.files,...available])],state.accounts);
                syncSelection();
            });
            selectAll.dataset.uwFocus='all-videos';selectAll.disabled=!available.length||this.saving;
            const heading=node('div',undefined,'section-label uw-library-heading');
            const tools=node('div',undefined,'uw-library-tools');tools.append(selectAll,this.button('Chuẩn bị nội dung / AI',()=>this.deps.prepare(),'btn secondary'));
            heading.append(node('h3','Thư viện video'),count,...(library.hidden?[node('small',`${library.hidden} video đã thuộc ô khác nên không hiện ở đây`,'uw-hidden-note')]:[]),node('small','Bấm để chọn · Ctrl/Shift chọn nhiều · Kéo chuột quét vùng','uw-selection-hint'),tools);this.host.append(heading);const grid=node('div',undefined,'video-grid');grid.tabIndex=-1;
            const pages=Math.max(1,Math.ceil(videos.length/VIDEO_PAGE_SIZE));this.videoPage=Math.min(this.videoPage,pages-1);
            const changePage=offset=>{this.videoPage+=offset;this.render();};
            if(pages>1){
                const navigation=node('nav',undefined,'uw-library-tools uw-library-pagination');navigation.setAttribute('aria-label','Trang thư viện video');
                const previous=this.button('Trang trước',()=>changePage(-1)),next=this.button('Trang sau',()=>changePage(1));
                previous.dataset.uwFocus='previous-video-page';next.dataset.uwFocus='next-video-page';
                previous.disabled=this.videoPage===0;next.disabled=this.videoPage===pages-1;
                navigation.append(previous,node('span',`Trang ${this.videoPage+1}/${pages} · ${videos.length} video`),next);this.host.append(navigation);
            }
            const syncSelection=()=>{
                for(const checkbox of grid.querySelectorAll('[data-route-video]')){
                    checkbox.checked=Object.hasOwn(d.rows,checkbox.dataset.routeVideo);
                    checkbox.closest('.uw-video-card').classList.toggle('selected',checkbox.checked);
                }
                count.textContent=d.files.length+' video trong ô';
                stable(selectAll,available.length&&available.every(file=>Object.hasOwn(d.rows,file))?'Bỏ chọn tất cả':'Chọn tất cả',['Chọn tất cả','Bỏ chọn tất cả']);
                this.renderFooter();this.status(this.selectionStatus());
            };
            const offset=this.videoPage*VIDEO_PAGE_SIZE;
            videos.slice(offset,offset+VIDEO_PAGE_SIZE).forEach(v=>{
                const card=node('article',undefined,'uw-video-card'),image=this.media(v,'uw-thumb'),info=node('div',undefined,'uw-video-info'),label=node('label'),check=node('input');
                check.type='checkbox';check.dataset.routeVideo=v.filename;check.dataset.uwFocus='file:'+v.filename;
                check.onchange=()=>{this.setFiles(check.checked?[...d.files,v.filename]:d.files.filter(file=>file!==v.filename),state.accounts);syncSelection();};
                const metadata=node('small',v.metadataLabel||v.filename);metadata.dataset.uwMediaMetadata='';
                label.append(check,node('strong',v.title));info.append(label,metadata);
                if(v.description)info.append(node('p',v.description));
                const edit=this.button('✎',()=>this.deps.editVideo(v.filename),'btn secondary uw-edit-content');edit.setAttribute('aria-label','Chỉnh nội dung '+v.title);edit.title='Chỉnh nội dung';image.append(edit);
                const menu = node('div', undefined, 'uw-video-menu');
                menu.setAttribute('popover', 'auto');
                const detach = this.button('Bỏ khỏi ô đăng', () => {
                    this.setFiles(d.files.filter(file => file !== v.filename), state.accounts);
                    syncSelection();
                    menu.hidePopover();
                }, 'btn secondary');
                menu.append(detach);
                menu.append(this.button('Xóa khỏi thư viện', () => {
                    menu.hidePopover();
                    void window.AutoPostDeleteVideo(v.filename);
                }, 'btn danger'));
                card.addEventListener('contextmenu', event => {
                    event.preventDefault();
                    if (this.saving || this.importBusy) return;
                    detach.hidden = !d.files.includes(v.filename);
                    menu.showPopover();
                    menu.style.left = Math.max(8, Math.min(event.clientX, innerWidth - menu.offsetWidth - 8)) + 'px';
                    menu.style.top = Math.max(8, Math.min(event.clientY, innerHeight - menu.offsetHeight - 8)) + 'px';
                    menu.querySelector('button')?.focus();
                });
                if(v.durationLabel)image.append(node('span',v.durationLabel,'uw-duration'));
                card.append(image,info,menu);grid.append(card);
            });this.host.append(grid);syncSelection();this.bindVideoSelection(grid,available,state,syncSelection);
            if(!state.videos.length)this.host.append(node('p','Chưa có video. Thêm video từ máy để bắt đầu.','empty-state'));
            else if(!videos.length)this.host.append(node('p','Mọi video đã thuộc ô khác. Thêm video mới hoặc bỏ video khỏi ô kia.','empty-state'));
            if(d.id)this.host.append(this.button('Xóa ô đăng',async()=>{if(!await window.AutoPostConfirm('Xóa ô đăng', 'Xóa ô đăng và các kết nối? Video vẫn được giữ trong thư viện.'))return;try{await this.deps.remove(d.id);this.deps.close();this.draft=null;}catch(error){this.status(error.message,true);}},'btn danger uw-delete-group'));
        }
        /* Windows-style picking. A plain click or drag only replaces the open page, so a selection on other pages is never lost out of sight. */
        bindVideoSelection(grid,available,state,syncSelection){
            const d=this.draft,DRAG_START=5;
            const pageFiles=()=>[...grid.querySelectorAll('[data-route-video]:not(:disabled)')].map(input=>input.dataset.routeVideo);
            const offPage=()=>{const page=new Set(pageFiles());return d.files.filter(file=>!page.has(file));};
            const commit=files=>{
                const next=new Set(files),kept=d.files.filter(file=>next.has(file)),known=new Set(kept);
                this.setFiles([...kept,...[...next].filter(file=>!known.has(file))],state.accounts);syncSelection();
            };
            const between=(from,to)=>{const a=available.indexOf(from),b=available.indexOf(to);if(b<0)return [];return a<0?[to]:available.slice(Math.min(a,b),Math.max(a,b)+1);};
            const pick=(file,event)=>{
                const additive=event.ctrlKey||event.metaKey;
                if(event.shiftKey){this.videoAnchor??=file;commit([...(additive?d.files:offPage()),...between(this.videoAnchor,file)]);return;}
                this.videoAnchor=file;
                commit(!additive?[...offPage(),file]:Object.hasOwn(d.rows,file)?d.files.filter(item=>item!==file):[...d.files,file]);
            };
            let suppressClick=false;
            grid.addEventListener('dragstart',event=>event.preventDefault());
            grid.addEventListener('keydown',event=>{
                if(!(event.ctrlKey||event.metaKey)||event.shiftKey||event.altKey||event.key.toLowerCase()!=='a')return;
                event.preventDefault();commit([...d.files,...available]);
            });
            grid.addEventListener('click',event=>{
                if(suppressClick){suppressClick=false;event.preventDefault();return;}
                if(event.target.closest('button'))return;
                if(event.target.matches('[data-route-video]')){
                    const file=event.target.dataset.routeVideo;
                    if(!event.shiftKey){this.videoAnchor=file;return;}
                    // A cancelled checkbox click restores its old state after this handler returns.
                    event.preventDefault();pick(file,event);setTimeout(syncSelection);return;
                }
                const card=event.target.closest('.uw-video-card');
                if(!card){if(!event.ctrlKey&&!event.metaKey&&!event.shiftKey)commit(offPage());return;}
                event.preventDefault();
                const input=card.querySelector('[data-route-video]');
                if(!input.disabled)pick(input.dataset.routeVideo,event);
            });
            grid.addEventListener('pointerdown',down=>{
                suppressClick=false;
                if(down.button!==0||down.pointerType!=='mouse'||down.target.closest('button,input'))return;
                const scroller=this.host.closest('.map-upload-modal-body')||document.scrollingElement;
                const toGrid=event=>{const box=grid.getBoundingClientRect();return {x:Math.max(0,Math.min(box.width,event.clientX-box.left)),y:Math.max(0,Math.min(box.height,event.clientY-box.top))};};
                const origin=toGrid(down);
                let last=down,marquee=null,frame=0,cards=[],base=new Set,picked=[];
                const toggles=down.ctrlKey||down.metaKey;
                const update=()=>{
                    const point=toGrid(last),left=Math.min(origin.x,point.x),top=Math.min(origin.y,point.y),right=Math.max(origin.x,point.x),bottom=Math.max(origin.y,point.y);
                    marquee.style.cssText=`left:${left}px;top:${top}px;width:${right-left}px;height:${bottom-top}px`;
                    picked=cards.filter(card=>card.left<right&&card.right>left&&card.top<bottom&&card.bottom>top).map(card=>card.file);
                    const next=new Set(base);picked.forEach(file=>toggles&&base.has(file)?next.delete(file):next.add(file));
                    cards.forEach(card=>{const on=next.has(card.file);card.input.checked=on;card.node.classList.toggle('selected',on);});
                    return next;
                };
                const tick=()=>{
                    const view=scroller.getBoundingClientRect(),EDGE=40,over=last.clientY<view.top+EDGE?last.clientY-view.top-EDGE:last.clientY>view.bottom-EDGE?last.clientY-view.bottom+EDGE:0;
                    if(over)scroller.scrollTop+=Math.max(-24,Math.min(24,over/2));
                    update();frame=requestAnimationFrame(tick);
                };
                const begin=()=>{
                    const box=grid.getBoundingClientRect();
                    cards=[...grid.querySelectorAll('.uw-video-card')].flatMap(node=>{
                        const input=node.querySelector('[data-route-video]');if(input.disabled)return [];
                        const rect=node.getBoundingClientRect();
                        return [{node,input,file:input.dataset.routeVideo,left:rect.left-box.left,right:rect.right-box.left,top:rect.top-box.top,bottom:rect.bottom-box.top}];
                    });
                    base=new Set(toggles||down.shiftKey?d.files:offPage());
                    marquee=node('div',undefined,'uw-marquee');grid.append(marquee);grid.setPointerCapture(down.pointerId);
                    frame=requestAnimationFrame(tick);
                };
                const move=event=>{if(event.pointerId!==down.pointerId)return;last=event;if(!marquee&&Math.hypot(event.clientX-down.clientX,event.clientY-down.clientY)>=DRAG_START)begin();};
                const finish=event=>{
                    if(event.pointerId!==down.pointerId)return;
                    window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',finish);window.removeEventListener('pointercancel',finish);
                    if(!marquee)return;
                    cancelAnimationFrame(frame);last=event;
                    const next=update();marquee.remove();suppressClick=true;
                    if(picked.length)this.videoAnchor=picked[0];
                    commit(next);
                };
                window.addEventListener('pointermove',move);window.addEventListener('pointerup',finish);window.addEventListener('pointercancel',finish);
            });
        }
        renderAccounts(state){
            this.host.append(node('h3','Chọn nơi đăng'),node('p','Chọn tài khoản dưới mục RPA hoặc API để dùng cách đăng tương ứng. Lượt của tài khoản đang tắt được giữ trong lịch và bỏ qua khi chạy.','schedule-hint'));
            const grid=node('div',undefined,'destination-grid');
            for(const [platform,title] of Object.entries(state.platforms)){
                if(this.pendingPlatform&&platform!==this.pendingPlatform)continue;
                const section=node('section',undefined,'destination-platform');
                section.dataset.platform=platform;
                const heading=node('h3',title);
                heading.prepend(window.AutoPostPlatformIcon(platform));
                section.append(heading);
                const accounts=state.accounts.filter(account=>account.platform===platform);
                for(const [mode,label] of [['browser','RPA'],['api','API']]){
                    const matches=accounts.filter(account=>(account.connection==='api'?'api':'browser')===mode);
                    if(!matches.length)continue;
                    const choices=node('div',undefined,'uw-method-accounts');
                    choices.dataset.routeMethod=mode;
                    choices.append(node('h4',label));
                    for(const account of matches){
                        const row=node('label',undefined,'account-choice'),check=node('input'),text=node('div');
                        const count=this.rowsFor(account.id).length;
                        check.type='checkbox';
                        check.dataset.routeAccount=account.id;
                        check.dataset.uwFocus='account:'+account.id;
                        check.checked=count>0;
                        check.indeterminate=count>0&&count<this.draft.files.length;
                        check.disabled=!account.enabled&&!count;
                        check.onchange=()=>this.setAccount(account,check.checked);
                        const name=account.detected_name||account.name||'Chưa đăng nhập';
                        text.append(node('strong',name),node('small',account.detected_handle||account.identity_hint||'Chưa đọc @ tài khoản'));
                        text.append(node('small',`${account.enabled?'': 'Đang tắt · '}${count}/${this.draft.files.length} video`,'uw-account-count'));
                        row.append(check,node('span',name.slice(0,2).toUpperCase(),'account-avatar'),text);
                        choices.append(row);
                    }
                    section.append(choices);
                }
                if(!accounts.length)section.append(node('p','Chưa có tài khoản kết nối.','account-empty'));
                section.append(this.button('Quản lý tài khoản',()=>this.deps.manageAccounts(platform),'btn secondary uw-manage-platform'));
                grid.append(section);
            }
            this.host.append(grid);
        }
        renderSchedules(state){
            const intro=node('div',undefined,'uw-schedule-intro');
            intro.append(node('h3','Thiết lập lịch theo nền tảng'),node('p','Đặt lịch chung cho từng nền tảng. Bấm Từng video khi cần đổi giờ hoặc bỏ một lượt.','schedule-hint'));
            this.host.append(intro);
            if(this.detaching)this.host.append(node('p','Sẽ bỏ các lượt đăng tới '+state.platforms[this.detaching]+' của ô này khi bạn lưu.','schedule-hint'));
            if(!this.selectedAccounts().length)this.host.append(node('p','Ô đăng sẽ được giữ với các video hiện có. Nối lại khi bạn muốn đặt lịch.','empty-state'));
            const active=Object.entries(state.platforms).map(([platform,title])=>({platform,title,accounts:state.accounts.filter(a=>a.platform===platform&&this.rowsFor(a.id).length)})).filter(item=>item.accounts.length);
            if(this.schedulePanel===undefined)this.schedulePanel=active.find(item=>this.rule(item.platform).mode==='custom')?.platform??null;
            active.forEach(item=>this.host.append(this.scheduleSection(item,state)));
            const list=this.host.querySelector('.uw-exception-list');
            if(list&&this.exceptionScroll?.key===list.dataset.scrollKey)list.scrollTop=this.exceptionScroll.top;
        }
        scheduleSection({platform,title,accounts},state){
            const rule=this.rule(platform),expanded=this.schedulePanel===platform,section=node('section',undefined,'schedule-section');
            section.dataset.platform=platform;section.classList.toggle('is-expanded',expanded);
            const ids=new Set(accounts.map(a=>a.id)),rows=this.draft.files.flatMap(file=>this.draft.rows[file].filter(row=>ids.has(row.account_id)));
            const times=rows.map(row=>row.scheduled_for).filter(Boolean).sort(),heading=node('div',undefined,'uw-schedule-platform');
            const platformHeading=node('h3',title);platformHeading.prepend(window.AutoPostPlatformIcon(platform));heading.append(platformHeading,node('small',`${accounts.length} tài khoản · ${rows.length} lượt`));
            if(times.length)heading.append(node('small',times[0]===times.at(-1)?shortTime(times[0]):`${shortTime(times[0])} → ${shortTime(times.at(-1))}`,'uw-schedule-range'));
            // Past times are refused at Preview; say so here, where they are fixed.
            const past=rows.filter(row=>this.isPast(row)).length;
            let shiftButton;
            if(past){
                shiftButton=this.button('Dời lịch đã qua sang tương lai',()=>{
                    const now=Date.now();
                    const shift=Math.max(0,...rows.filter(row=>row.scheduled_for).map(row=>
                        Date.parse(window.AutoPostMinimumScheduleTime(row.timezone,now,SCHEDULE_BUFFER_MINUTES)+'Z')-Date.parse(row.scheduled_for+'Z')));
                    for(const row of Object.values(this.draft.rows).flat()){
                        if(!ids.has(row.account_id)||!row.scheduled_for)continue;
                        row.scheduled_for=new Date(Date.parse(row.scheduled_for+'Z')+shift).toISOString().slice(0,16);
                        row.compatibility_acknowledged=false;
                    }
                    if(rule.start)rule.start=new Date(Date.parse(rule.start+'Z')+shift).toISOString().slice(0,16);
                    this.render();
                },'btn secondary uw-shift-past');
            }
            if(past){const warn=node('small',`${past} lượt đã qua giờ, hãy đặt lại lịch`,'uw-schedule-past');warn.setAttribute('role','status');heading.append(warn);section.dataset.past='true';}
            const fields=node('div',undefined,'config-top uw-schedule-fields'),mode=node('select');
            mode.setAttribute('aria-label','Cách đăng '+title);
            [['sequence','Đăng liên tiếp'],['spread','Giãn ngày tự động'],['custom','Tùy chỉnh từng lượt']].forEach(([value,text])=>mode.add(new Option(text,value)));
            mode.value=rule.mode;
            mode.onchange=()=>{rule.mode=mode.value;if(rule.mode==='custom')this.schedulePanel=platform;this.recalculate(platform);this.render();};
            const start=node('input');start.type='datetime-local';start.value=rule.start;start.required=true;start.name='start_'+platform;start.setAttribute('aria-label','Bắt đầu · '+title);
            start._autoPostTimeZone=()=>rule.timezone;
            start._autoPostScheduleReference=()=>this.scheduleReference;
            start.min=this.minimumTime(rule.timezone);
            start.onchange=()=>{
                if(start.value<this.minimumTime(rule.timezone)){
                    start.value=rule.start;this.status('Chọn ngày giờ trong tương lai.',true);return;
                }
                rule.start=start.value;this.recalculate(platform);this.render();
            };
            const spacing=node('input');spacing.type='number';spacing.min=0;spacing.max=365;spacing.step=1;spacing.value=rule.spacing;spacing.disabled=rule.mode!=='spread';spacing.setAttribute('aria-label','Giãn ngày · '+title);
            spacing.onchange=()=>{rule.spacing=Number(spacing.value);this.recalculate(platform);this.render();};
            const zone=zones(node('select'),rule.timezone);zone.required=true;zone.setAttribute('aria-label','Múi giờ · '+title);
            zone.onchange=()=>{rule.timezone=zone.value;this.draft.files.forEach(file=>this.draft.rows[file].forEach(row=>{if(ids.has(row.account_id)&&row.timezone!==zone.value)Object.assign(row,{timezone:zone.value,compatibility_acknowledged:false});}));this.render();};
            [['Cách đăng',mode],['Bắt đầu',start],['Giãn ngày',spacing],['Múi giờ',zone]].forEach(([text,input])=>{const label=node('label',text);label.append(input);fields.append(label);});
            const toggle=this.button(expanded?'Thu gọn':'Từng video',()=>{this.schedulePanel=expanded?null:platform;this.render();},'btn secondary uw-schedule-toggle');
            stable(toggle,expanded?'Thu gọn':'Từng video',['Từng video','Thu gọn']);
            toggle.dataset.uwScheduleToggle=platform;toggle.dataset.uwFocus='schedule:'+platform;toggle.setAttribute('aria-expanded',String(expanded));toggle.setAttribute('aria-label','Tùy chỉnh từng video · '+title);
            section.append(heading,fields,toggle);
            if(shiftButton)section.append(shiftButton);
            if(expanded)section.append(this.exceptionPanel(platform,rule,accounts,state));
            return section;
        }
        exceptionPanel(platform,rule,accounts,state){
            const panel=node('div',undefined,'video-exceptions'),chosen=accounts.find(a=>a.id===this.scheduleAccounts[platform])||accounts[0];
            const accountName=account=>(account.detected_name||account.name)+(account.identity_hint?' · '+account.identity_hint:'');
            if(accounts.length>1){
                const switcher=node('div',undefined,'uw-schedule-accounts');switcher.setAttribute('role','group');switcher.setAttribute('aria-label','Chọn tài khoản để chỉnh');
                accounts.forEach(account=>{
                    const pick=this.button(`${account.detected_name||account.name} · ${this.rowsFor(account.id).length}`,()=>{this.scheduleAccounts[platform]=account.id;this.render();},'btn secondary');
                    pick.setAttribute('aria-pressed',String(account.id===chosen.id));pick.dataset.uwFocus='schedule-account:'+account.id;pick.title=accountName(account);switcher.append(pick);
                });
                panel.append(switcher);
            }
            const block=node('div',undefined,'exception-account'),list=node('div',undefined,'uw-exception-list');
            if(accounts.length===1)block.append(node('strong',accountName(chosen)));
            list.dataset.scrollKey=platform+':'+chosen.id;
            for(const file of this.draft.files){
                const row=this.draft.rows[file].find(target=>target.account_id===chosen.id);
                const line=node('div',undefined,'exception-row'),label=node('label'),check=node('input'),date=node('input'),title=this.deps.media(file).title;
                check.type='checkbox';check.checked=Boolean(row);check.dataset.uwFocus='exception:'+file+':'+chosen.id;
                const name=node('span',title);name.title=title;label.append(check,name);
                date.type='datetime-local';date.value=row?.scheduled_for||rule.start;date.required=Boolean(row);date.disabled=!row;
                date._autoPostTimeZone=()=>row?.timezone||rule.timezone;
                date._autoPostScheduleReference=()=>this.scheduleReference;
                date.min=this.minimumTime(date._autoPostTimeZone());
                if(this.isPast(row)){date.setAttribute('aria-invalid','true');date.title='Lịch này đã qua giờ';}
                date.setAttribute('aria-label','Lịch riêng '+file+' tới '+chosen.name);
                check.onchange=()=>{
                    this.draft.normal.delete(chosen.id);
                    if(check.checked)this.draft.rows[file].push(this.makeRow(chosen,file));
                    else this.draft.rows[file]=this.draft.rows[file].filter(target=>target.account_id!==chosen.id);
                    rule.mode='custom';this.render();
                };
                date.onchange=()=>{
                    if(date.value<this.minimumTime(row.timezone)){
                        date.value=row.scheduled_for;this.status('Chọn ngày giờ trong tương lai.',true);return;
                    }
                    row.scheduled_for=date.value;row.compatibility_acknowledged=false;rule.mode='custom';this.render();
                };
                line.append(label,date);
                if(row)this.renderTargetOptions(line,row,state.postTypes?.[platform]||[]);
                list.append(line);
            }
            block.append(list);panel.append(block);
            return panel;
        }
        renderTargetOptions(line,row,types){
            const options=node('details',undefined,'uw-target-options');
            options.append(node('summary','Tùy chọn'));
            const zoneLabel=node('label','Múi giờ của lượt đăng'),zone=node('select');
            // The ~400-zone list is built only when this row's options open; 50 rows stay light.
            zone.add(new Option(row.timezone,row.timezone));zone.value=row.timezone;
            options.addEventListener('toggle',()=>{if(options.open&&zone.options.length===1){zone.replaceChildren();zones(zone,row.timezone);}});
            zone.onchange=()=>{row.timezone=zone.value;row.compatibility_acknowledged=false;this.render();};
            if(types.length>1){
                const typeLabel=node('label','Loại bài'),select=node('select');
                types.forEach(([value,title])=>select.add(new Option(title,value)));
                select.value=row.post_type;
                select.onchange=()=>{row.post_type=select.value;row.compatibility_acknowledged=false;};
                typeLabel.append(select);options.append(typeLabel);
            }
            zoneLabel.append(zone);options.append(zoneLabel);line.append(options);
        }
        resume(){if(this.draft&&!this.saving){const allowed=new Set(this.deps.state().accounts.map(a=>a.id));for(const file of this.draft.files)this.draft.rows[file]=this.draft.rows[file].filter(r=>allowed.has(r.account_id));this.draft.normal=new Set([...this.draft.normal].filter(id=>allowed.has(id)));this.setFiles(this.draft.files.filter(f=>this.currentFiles().includes(f)));this.render();this.deps.mount(this.host,this.draft.name);}}
        refreshMedia(filename){
            if(!this.host.checkVisibility())return;
            const info=this.deps.media(filename);
            for(const frame of this.host.querySelectorAll('[data-media-file]')){
                if(frame.dataset.mediaFile!==filename)continue;
                if(info.thumbnailState!=='loading'){frame.classList.remove('is-loading');frame.removeAttribute('aria-busy');}
                if(!info.thumbnail&&info.thumbnailState==='none'&&!frame.querySelector('img,.uw-media-fallback'))frame.prepend(node('span','▶','uw-media-fallback'));
                if(info.thumbnail&&frame.querySelector('img')?.src!==info.thumbnail){
                    let image=frame.querySelector('img');
                    if(!image){image=node('img');image.alt='';image.decoding='async';frame.querySelector('.uw-media-fallback')?.remove();frame.prepend(image);}
                    image.src=info.thumbnail;
                }
                const metadata=frame.nextElementSibling?.querySelector('[data-uw-media-metadata]');
                if(metadata)metadata.textContent=info.metadataLabel;
                if(info.durationLabel&&!frame.querySelector('.uw-duration'))frame.append(node('span',info.durationLabel,'uw-duration'));
            }
        }
        importStatus({message,busy}){
            this.importMessage=message;this.importBusy=busy;
            const status=this.host.querySelector('.uw-import-status'),upload=this.host.querySelector('[data-uw-upload]');
            if(status){status.textContent=message;status.hidden=!message;}
            if(upload)upload.disabled=busy;
        }
        imported(files){
            if(!this.draft||this.uploadDraft!==this.draft)return;
            this.uploadDraft=null;
            const names=this.currentFiles(),known=new Set(names),shown=this.library(this.deps.state()).videos.map(video=>video.filename);
            const available=files.filter(file=>shown.includes(file));
            this.draft.known=known;
            if(!available.length)return;
            this.setFiles([...new Set([...this.draft.files,...available])]);
            this.videoPage=Math.floor(shown.indexOf(available[0])/VIDEO_PAGE_SIZE);
            if(this.step===0&&this.host.checkVisibility())this.render();
        }
        libraryChanged(){
            if(!this.draft)return;
            const names=this.currentFiles(),changed=names.length!==this.draft.known.size||names.some(name=>!this.draft.known.has(name));
            this.draft.known=new Set(names);
            if(this.step===0&&changed&&this.host.checkVisibility())this.render();
        }
    }
    window.AutoPostUploadWorkspaceEditor=UploadWorkspaceEditor;
})();
