/* Upload map: positioning is visual; connection callbacks edit canonical workspace targets. */
(() => {
    'use strict';
    const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
    const svg=tag=>document.createElementNS('http://www.w3.org/2000/svg',tag);
    class UploadFlowMap {
        constructor(host) {
            this.positions=new Map();this.nodes=new Map();this.edges=[];this.view={x:28,y:30,scale:1};this.initialized=false;this.userView=false;this.drag=null;
            this.host=host;this.connection=null;this.edgeSides=[];this.onConnect=null;this.onCreate=null;this.onEdgeOpen=null;
            this.selectedKey=null;
            const toolbar=make('div',undefined,'upload-map-toolbar'),toolbarGroup=make('div',undefined,'toolbar-group');toolbar.append(toolbarGroup);
            const tools=[['Thu nhỏ','−',()=>this.zoom(1/1.2)],['Phóng to','+',()=>this.zoom(1.2)],['Vừa khung','Vừa khung',()=>this.fit()],['Bố cục ban đầu','Đặt lại',()=>this.resetLayout()]];
            tools.forEach(([label,text,action])=>{const button=make('button',text,'btn secondary');button.type='button';button.setAttribute('aria-label',label);button.addEventListener('click',action);toolbarGroup.append(button);});
            this.arrangeButton=make('button','Sắp xếp','btn secondary');this.arrangeButton.type='button';this.arrangeButton.hidden=true;this.arrangeButton.onclick=()=>this.arrange();toolbarGroup.append(this.arrangeButton);
            this.meter=make('output','100%','upload-map-zoom');this.meter.setAttribute('aria-label','Tỷ lệ bản đồ');toolbarGroup.insertBefore(this.meter,toolbarGroup.children[1]);
            this.tip=make('span','Kéo nền để di chuyển · Ctrl + cuộn để thu/phóng','canvas-tip');toolbar.append(this.tip);
            const hint=make('p','Kéo nền để di chuyển · kéo ô để sắp xếp · Ctrl + cuộn để thu/phóng. Khi chọn một ô, dùng phím mũi tên để di chuyển ô.','upload-map-hint');
            hint.id='upload-map-help';
            this.hint=hint;
            this.viewport=make('div',undefined,'upload-map-viewport');this.viewport.tabIndex=0;this.viewport.setAttribute('role','region');this.viewport.setAttribute('aria-label','Bản đồ nhóm video và tài khoản');this.viewport.setAttribute('aria-describedby',hint.id);
            this.grid=make('div',undefined,'upload-map-grid');this.grid.setAttribute('aria-hidden','true');
            this.stage=make('div',undefined,'upload-map-stage');
            this.lines=svg('svg');this.lines.classList.add('upload-map-lines');this.lines.setAttribute('aria-hidden','true');
            this.sources=make('div',undefined,'upload-map-sources');
            this.track=make('ol',undefined,'upload-flow-track');this.track.setAttribute('aria-label','Tài khoản theo thứ tự xử lý');
            this.stage.append(this.lines,this.sources,this.track);this.viewport.append(this.grid,this.stage);
            this.empty=make('p','Chuột phải trên nền để tạo ô đăng hoặc ô nền tảng.','upload-map-empty');this.empty.hidden=true;this.viewport.append(this.empty);
            this.footer=make('footer',undefined,'upload-map-footer');this.footerSummary=make('span','');this.footer.append(make('span','Cấu hình được lưu theo người dùng'),this.footerSummary);host.append(toolbar,hint,this.viewport,this.footer);
            this.viewport.addEventListener('pointerdown',event=>this.pointerDown(event));
            this.viewport.addEventListener('pointermove',event=>this.pointerMove(event));
            this.viewport.addEventListener('pointerup',event=>this.finishDrag(event));
            this.viewport.addEventListener('pointercancel',event=>this.finishDrag(event,true));
            this.viewport.addEventListener('click',event=>{
                if(!this.skipClick)return;
                this.skipClick=false;event.preventDefault();event.stopImmediatePropagation();
            },true);
            this.viewport.addEventListener('lostpointercapture',event=>this.finishDrag(event));
            this.viewport.addEventListener('keydown',event=>this.keyDown(event));
            this.viewport.addEventListener('focusin',event=>{
                const node=event.target.closest('[data-map-key]');if(!node||this.drag||this.restoringFocus)return;
                this.userView=true;
                const bounds=node.getBoundingClientRect(),frame=this.viewport.getBoundingClientRect();
                this.view.x+=bounds.left<frame.left+12?frame.left+12-bounds.left:bounds.right>frame.right-12?frame.right-12-bounds.right:0;
                this.view.y+=bounds.top<frame.top+12?frame.top+12-bounds.top:bounds.bottom>frame.bottom-12?frame.bottom-12-bounds.bottom:0;
                this.applyView();
            });
            this.viewport.addEventListener('wheel',event=>{if(!event.ctrlKey||this.drag)return;event.preventDefault();const rect=this.viewport.getBoundingClientRect();this.zoom(event.deltaY<0?1.12:1/1.12,event.clientX-rect.left,event.clientY-rect.top);},{passive:false});
            this.observer=new ResizeObserver(()=>{if((!this.initialized||!this.userView)&&this.nodes.size&&this.viewport.clientWidth)this.initialView();else this.drawLines();});this.observer.observe(this.viewport);
            this.visibilityObserver=new IntersectionObserver(entries=>{this.viewport.dataset.visible=String(entries[0].isIntersecting);});this.visibilityObserver.observe(this.viewport);
            this.context=make('div',undefined,'upload-map-context');this.context.hidden=true;this.context.setAttribute('role','menu');
            document.body.append(this.context);
            this.viewport.addEventListener('contextmenu',event=>{
                if(!this.onCreate)return;
                event.preventDefault();
                if(this.connection){this.cancelConnection();return;}
                this.openContext(event.target,event.clientX,event.clientY);
            });
            document.addEventListener('pointerdown',event=>{if(!this.context.contains(event.target))this.context.hidden=true;});
            this.context.addEventListener('keydown',event=>this.contextKey(event));
            this.applyView();
        }
        update(accountNodes,targets,{videoCount=0,platformMode=false,onSourceOpen=null,sourceGroups=null,onConnect=null,onCreate=null,onEdgeOpen=null,edgeSides=[],mediaFor=null,contextActions=null}={}) {
            this.lastTargets=targets;this.lastGroups=sourceGroups;this.footerSummary.textContent=`${sourceGroups?.length??0} ô đăng · ${targets.length} lượt đăng`;this.onConnect=onConnect;this.onCreate=onCreate;this.onEdgeOpen=onEdgeOpen;this.edgeSides=edgeSides;this.mediaFor=mediaFor;
            this.contextActions=contextActions;
            this.viewport.classList.toggle('context-map',Boolean(contextActions));
            this.lines.setAttribute('aria-hidden',String(!contextActions));
            this.arrangeButton.hidden=!contextActions;
            this.tip.textContent=contextActions?'Chuột phải để tạo ô hoặc nối dây · Bấm ô để làm nổi đường nối':'Kéo nền để di chuyển · Ctrl + cuộn để thu/phóng';
            if(contextActions)this.hint.textContent='Chuột phải trên nền để tạo ô, hoặc trên ô đăng để nối dây. Chọn điểm cắm để nối. Chuột phải, bấm nền trống hoặc Esc để hủy. Kéo nền để di chuyển và dùng Ctrl + cuộn để thu phóng. Shift + F10 mở menu bằng bàn phím.';
            this.platformMode=platformMode;this.viewport.classList.toggle('platform-map',platformMode);
            const focused=document.activeElement?.closest('[data-map-key]')?.dataset.mapKey;
            const focusedControl=document.activeElement?.dataset.mapControl;
            const scrolls=new Map([...this.nodes].map(([key,node])=>[key,node.querySelector('.platform-account-list')?.scrollTop||0]));
            const previousKeys=new Set(this.nodes.keys());this.nodes.clear();
            accountNodes.forEach((node,index)=>{
                const key='account:'+node.dataset.accountId;if(onConnect)node.classList.add('upload-map-node');node.dataset.mapKey=key;node.tabIndex=0;
                node.setAttribute('aria-label',`${index+1}. ${node.querySelector('strong')?.textContent}. ${node.querySelector('.upload-flow-state')?.textContent}. Dùng phím mũi tên để di chuyển ô.`);
                this.nodes.set(key,node);
                if(!this.positions.has(key))this.positions.set(key,onConnect?{x:630+(index%2)*300,y:45+Math.floor(index/2)*260}:{x:360+(index%3)*294,y:70+Math.floor(index/3)*(platformMode?430:300)});if(onConnect)this.addPorts(node,key,false);
            });
            const destination=row=>platformMode?row.platform:(row.account_id||JSON.stringify([row.platform,row.account_name]));
            const byVideo=new Map();
            targets.forEach(row=>{if(!row.filename)return;if(!byVideo.has(row.filename))byVideo.set(row.filename,[]);byVideo.get(row.filename).push(destination(row));});
            const groups=new Map();
            if(platformMode&&sourceGroups){sourceGroups.forEach(group=>groups.set(group.id,{...group,ids:[...new Set(targets.filter(row=>group.files.includes(row.filename)).map(destination))]}));}
            else if(platformMode)groups.set('batch',{ids:[...new Set(targets.map(destination))],files:[...byVideo.keys()],count:videoCount});
            else byVideo.forEach((ids,filename)=>{const key=JSON.stringify(ids);if(!groups.has(key))groups.set(key,{ids,files:[]});groups.get(key).files.push(filename);});
            if(!groups.size&&accountNodes.length&&!sourceGroups)groups.set('selected',{ids:accountNodes.map(node=>node.dataset.accountId),files:[],count:videoCount});
            const sources=[];const sourceEdges=[];
            [...groups.entries()].forEach(([signature,group],index)=>{
                const key='videos:'+signature,node=make('article',undefined,'upload-map-source');node.dataset.mapKey=key;node.tabIndex=0;
                const count=sourceGroups?group.files.length:platformMode?videoCount:(group.files.length||group.count||0);
                const title=group.name||(platformMode?'Lô video đang chọn':`Nhóm video ${index+1}`);
                const totalAccounts=new Set(targets.filter(row=>!sourceGroups||group.files.includes(row.filename)).map(row=>row.account_id||JSON.stringify([row.platform,row.account_name]))).size;
                node.append(make('small','NGUỒN VIDEO'),make('strong',title),make('span',`${count} video · ${platformMode?totalAccounts:group.ids.length} tài khoản`));
                group.files.slice(0,3).forEach(filename=>node.append(make('small',filename,'upload-map-filename')));
                if(group.files.length>3)node.append(make('small',`Và ${group.files.length-3} video khác`));
                if(!count)node.append(make('small','Chọn video ở bước 2 để chuẩn bị đăng.'));
                const openSource=group.onOpen||onSourceOpen;
                if(openSource){const open=make('button',group.onOpen?'Sửa nhóm đăng':'Xem / chỉnh sửa video','btn secondary');open.type='button';open.dataset.mapControl='source-open:'+signature;open.addEventListener('click',openSource);node.append(open);}
                if(onConnect){node.classList.add('node','source','upload-map-node');node.replaceChildren();const head=make('div',undefined,'node-head');head.append(make('span',String(index+1).padStart(2,'0'),'number'),make('strong','Ô đăng'));if(openSource){const menu=make('button','···','btn secondary');menu.type='button';menu.setAttribute('aria-label','Sửa ô '+title);menu.onclick=openSource;head.append(menu);}node.append(head);const body=make('div',undefined,'node-body');body.append(make('strong',title,'node-title'),make('div',`${count} video · ${group.ids.length} nền tảng`,'node-meta'));const strip=make('div',undefined,'film-strip');group.files.slice(0,3).forEach(file=>{const media=mediaFor?.(file),image=media?.thumbnail?make('img'):make('span','▶','video-placeholder');image.dataset.groupPreview=file;if(media?.thumbnail){image.decoding='async';image.src=media.thumbnail;image.alt=media.title||file;}strip.append(image);});body.append(strip);if(openSource){const open=make('button','Video · Tài khoản · Lịch','btn secondary');open.type='button';open.dataset.mapControl='source-open:'+signature;open.onclick=openSource;body.append(open);}node.append(body);const foot=make('div',undefined,'node-foot');const rows=targets.filter(row=>group.files.includes(row.filename)),finished=rows.filter(row=>['failed','submitted_unverified','published','scheduled','stopped','not_run'].includes(row.status)).length,live=rows.some(row=>row.status);foot.append(make('span',rows.length+' lượt đăng'),make('span',live?`${finished}/${rows.length} đã xử lý`:group.ids.length?'Đã cấu hình':'Chưa chọn nơi đăng'));node.append(foot);if(live){const progress=make('div',undefined,'run-progress');progress.style.width=(rows.length?finished/rows.length*100:0)+'%';progress.setAttribute('aria-label','Tiến độ xử lý, kết quả đăng cần xác minh');node.append(progress);}this.addPorts(node,key,true);}
                if(openSource)node.onMapOpen=openSource;
                node.setAttribute('aria-label',`${title}, ${count} video. Dùng phím mũi tên để di chuyển ô.`);
                if(!this.positions.has(key))this.positions.set(key,onConnect?{x:55,y:30+index*260}:{x:32,y:70+index*290});
                this.nodes.set(key,node);sources.push(node);
                group.ids.forEach(id=>sourceEdges.push([key,'account:'+id,targets.some(row=>row.status==='running'&&group.files.includes(row.filename)&&destination(row)===id)]));
            });
            for(const key of previousKeys)if(!this.nodes.has(key))this.positions.delete(key);
            this.track.replaceChildren(...accountNodes);this.sources.replaceChildren(...sources);
            this.nodes.forEach((node,key)=>{const list=node.querySelector('.platform-account-list');if(list)list.scrollTop=scrolls.get(key)||0;});
            this.edges=sourceEdges.filter(([from,to])=>this.nodes.has(from)&&this.nodes.has(to));
            if(this.selectedKey&&!this.nodes.has(this.selectedKey))this.selectedKey=null;
            this.empty.hidden=!contextActions||this.nodes.size>0;
            this.arrangeButton.disabled=this.nodes.size<2;
            this.nodes.forEach((node,key)=>this.place(key));
            if(this.drag?.key)this.nodes.get(this.drag.key)?.classList.add('is-dragging');
            if(this.drag?.key&&!this.nodes.has(this.drag.key))this.finishDrag(null,true);
            const changed=previousKeys.size!==this.nodes.size||[...this.nodes.keys()].some(key=>!previousKeys.has(key));
            const added=[...this.nodes.keys()].filter(key=>!previousKeys.has(key));
            if(contextActions&&this.nodes.size&&this.viewport.clientWidth&&(!this.initialized||this.addedNodesOverlap(added)))this.arrange(false);
            else if((!this.initialized||(!this.userView&&changed))&&this.nodes.size&&this.viewport.clientWidth)this.initialView();
            else if(!this.nodes.size){this.initialized=false;this.view={x:28,y:30,scale:1};this.applyView();}
            else this.drawLines();
            if(focused&&previousKeys.has(focused)){
                this.restoringFocus=true;const node=this.nodes.get(focused);
                const control=focusedControl&&[...(node?.querySelectorAll('[data-map-control]')||[])].find(item=>item.dataset.mapControl===focusedControl);
                (control||node)?.focus({preventScroll:true});this.restoringFocus=false;
            }
        }
        place(key) {const node=this.nodes.get(key),position=this.positions.get(key);if(node&&position)node.style.transform=`translate(${position.x}px, ${position.y}px)`;}
        addedNodesOverlap(added){
            const boxes=new Map([...this.nodes].map(([key,node])=>[key,{...this.positions.get(key),w:node.offsetWidth,h:node.offsetHeight}]));
            return added.some(key=>{
                const a=boxes.get(key);
                return [...boxes].some(([id,b])=>id!==key&&a.x<b.x+b.w+16&&b.x<a.x+a.w+16&&a.y<b.y+b.h+16&&b.y<a.y+a.h+16);
            });
        }
        initialView() {this.initialized=true;if(this.viewport.clientWidth>=700)this.fit(false);else{this.view={x:16,y:18,scale:.75};this.applyView();}}
        applyView(redraw=true) {
            const {x,y,scale}=this.view;this.stage.style.transform=`translate(${x}px, ${y}px) scale(${scale})`;
            this.grid.style.backgroundSize=`${24*scale}px ${24*scale}px`;this.grid.style.backgroundPosition=`${x}px ${y}px`;
            this.meter.value=`${Math.round(scale*100)}%`;this.meter.textContent=this.meter.value;
            if(redraw)this.drawLines();
        }
        zoom(factor,cx=this.viewport.clientWidth/2,cy=this.viewport.clientHeight/2) {
            if(!this.viewport.clientWidth)return;
            this.userView=true;
            const old=this.view.scale,next=Math.min(1.8,Math.max(.15,old*factor));
            this.view={x:cx-(cx-this.view.x)*next/old,y:cy-(cy-this.view.y)*next/old,scale:next};this.initialized=true;this.applyView();
        }
        fit(manual=true) {
            if(!this.nodes.size||!this.viewport.clientWidth)return;
            if(manual)this.userView=true;
            const bounds=[...this.nodes].map(([key,node])=>({...this.positions.get(key),width:node.offsetWidth,height:node.offsetHeight}));
            if(this.onConnect)this.lines.querySelectorAll('path:not(.is-draft)').forEach(line=>{const r=line.getBBox();bounds.push({x:r.x,y:r.y,width:r.width,height:r.height});});
            const left=Math.min(...bounds.map(p=>p.x)),top=Math.min(...bounds.map(p=>p.y));
            const width=Math.max(...bounds.map(p=>p.x+p.width))-left,height=Math.max(...bounds.map(p=>p.y+p.height))-top;
            const scale=Math.max(.15,Math.min(1,(this.viewport.clientWidth-48)/width,(this.viewport.clientHeight-48)/height));
            this.view={x:(this.viewport.clientWidth-width*scale)/2-left*scale,y:(this.viewport.clientHeight-height*scale)/2-top*scale,scale};this.initialized=true;this.applyView();
        }
        resetLayout() {
            this.finishDrag(null,true);this.userView=false;let account=0,source=0;
            this.nodes.forEach((node,key)=>{const isAccount=key.startsWith('account:');const i=isAccount?account++:source++;this.positions.set(key,this.onConnect?(isAccount?{x:630+(i%2)*300,y:45+Math.floor(i/2)*260}:{x:55,y:30+i*260}):(isAccount?{x:360+(i%3)*294,y:70+Math.floor(i/3)*(this.platformMode?430:300)}:{x:32,y:70+i*290}));this.place(key);});
            this.initialView();
        }
        arrange(manual=true) {
            if(!this.nodes.size||!this.viewport.clientWidth)return;
            if(manual){this.cancelConnection();this.finishDrag(null,true);}
            const sources=[...this.nodes.keys()].filter(key=>key.startsWith('videos:'));
            const platforms=[...this.nodes.keys()].filter(key=>key.startsWith('account:'));
            const average=(values,fallback)=>values.length?values.reduce((sum,v)=>sum+v,0)/values.length:fallback;
            const ports=new Map(this.edgeSides.map(edge=>[`${edge.group}:${edge.platform}`,edge]));
            const ranked=(keys,others,end)=>{
                const scores=new Map(keys.map((key,index)=>[key,average(this.edges
                    .filter(edge=>edge[end]===key).map(([from,to])=>{
                        const opposite=end===0?to:from;
                        const sides=ports.get(`${from.slice(7)}:${to.slice(8)}`);
                        const side=end===0?sides?.target_side:sides?.source_side;
                        const offset=side==='top' ? -0.3 : side==='bottom' ? 0.3 : 0;
                        return others.indexOf(opposite)+offset;
                    }),others.length+index)]));
                return [...keys].sort((a,b)=>scores.get(a)-scores.get(b));
            };
            const orderedSources=ranked(sources,platforms,0),orderedPlatforms=ranked(platforms,orderedSources,1);
            const wide=this.viewport.clientWidth>=700;
            this.verticalLayout=!wide;
            const pack=(keys,columns)=>{
                const rows=[];
                for(let index=0;index<keys.length;index+=columns)rows.push(keys.slice(index,index+columns));
                const widths=rows.map(row=>row.reduce((sum,key)=>sum+this.nodes.get(key).offsetWidth,0)+Math.max(0,row.length-1)*36);
                const width=Math.max(0,...widths);let y=0;
                const points=new Map();
                rows.forEach((row,index)=>{
                    let x=(width-widths[index])/2;
                    for(const key of row){points.set(key,{x,y});x+=this.nodes.get(key).offsetWidth+36;}
                    y+=Math.max(...row.map(key=>this.nodes.get(key).offsetHeight))+48;
                });
                return {points,width,height:Math.max(0,y-48)};
            };
            const columns=(count,limit)=>wide&&sources.length&&platforms.length&&count<=3
                ?1:Math.min(limit,Math.max(1,Math.ceil(Math.sqrt(count/1.6))));
            const sourceLayout=pack(orderedSources,columns(sources.length,wide?4:2));
            const targetLayout=pack(orderedPlatforms,columns(platforms.length,wide?3:2));
            const paired=sources.length&&platforms.length;
            const maxHeight=Math.max(sourceLayout.height,targetLayout.height),maxWidth=Math.max(sourceLayout.width,targetLayout.width);
            const apply=(layout,x,y)=>layout.points.forEach((point,key)=>{
                this.positions.set(key,{x:point.x+x,y:point.y+y});this.place(key);
            });
            apply(sourceLayout,wide?0:(maxWidth-sourceLayout.width)/2,wide?(maxHeight-sourceLayout.height)/2:0);
            apply(targetLayout,wide?(paired?sourceLayout.width+200:0):(maxWidth-targetLayout.width)/2,
                wide?(maxHeight-targetLayout.height)/2:(paired?sourceLayout.height+170:0));
            this.drawLines();this.fit(manual);
        }
        reset() {this.cancelConnection();this.finishDrag(null,true);this.positions.clear();this.selectedKey=null;this.initialized=false;this.userView=false;this.view={x:28,y:30,scale:1};}
        point(key,side){const node=this.nodes.get(key),p=this.positions.get(key);if(!node||!p)return null;const w=node.offsetWidth,h=node.offsetHeight;return {left:{x:p.x,y:p.y+h/2,nx:-1,ny:0},right:{x:p.x+w,y:p.y+h/2,nx:1,ny:0},top:{x:p.x+w/2,y:p.y,nx:0,ny:-1},bottom:{x:p.x+w/2,y:p.y+h,nx:0,ny:1}}[side];}
        curve(a,b){const bend=Math.max(65,Math.hypot(b.x-a.x,b.y-a.y)*.4);return `M ${a.x} ${a.y} C ${a.x+a.nx*bend} ${a.y+a.ny*bend}, ${b.x+(b.nx??-1)*bend} ${b.y+(b.ny??0)*bend}, ${b.x} ${b.y}`;}
        select(key) {
            this.selectedKey=key;
            this.viewport.dataset.hasSelection=String(Boolean(key));
            this.nodes.forEach((node,id)=>node.classList.toggle('is-map-selected',key===id));
            const endpoints=new Set(this.edges.filter(([from,to])=>key===from||key===to).flatMap(([from,to])=>[from,to]));
            this.nodes.forEach((node,id)=>node.classList.toggle('is-map-related',key!==id&&endpoints.has(id)));
            for(const wire of this.lines.querySelectorAll('.map-wire')){
                const related=key&&[wire.dataset.from,wire.dataset.to].includes(key);
                wire.classList.toggle('is-related',Boolean(related));
                wire.classList.toggle('is-unrelated',Boolean(key&&!related));
            }
        }
        canvasPoint(clientX,clientY){
            const box=this.viewport.getBoundingClientRect();
            return {x:(clientX-box.left-this.view.x)/this.view.scale,y:(clientY-box.top-this.view.y)/this.view.scale};
        }
        nearestSide(node,x,y){
            const box=node.getBoundingClientRect();
            const distances={left:Math.abs(x-box.left),right:Math.abs(x-box.right),top:Math.abs(y-box.top),bottom:Math.abs(y-box.bottom)};
            return Object.keys(distances).reduce((best,side)=>distances[side]<distances[best]?side:best,'right');
        }
        showContext(items,x,y,opener=this.viewport){
            this.contextOpener=opener;
            this.context.replaceChildren(...items.map(([label,action,danger=false])=>{
                const button=make('button',label,`btn ${danger?'danger':'secondary'}`);
                button.type='button';button.setAttribute('role','menuitem');
                button.onclick=()=>{this.context.hidden=true;action();};
                return button;
            }));
            if(!items.length){this.context.hidden=true;return;}
            this.context.hidden=false;
            this.context.style.left=Math.max(8,Math.min(x,innerWidth-this.context.offsetWidth-8))+'px';
            this.context.style.top=Math.max(8,Math.min(y,innerHeight-this.context.offsetHeight-8))+'px';
            this.context.firstElementChild.focus({preventScroll:true});
        }
        openContext(hit,x,y){
            const actions=this.contextActions;
            const node=hit.closest('[data-map-key]'),key=node?.dataset.mapKey,wire=hit.closest('.map-wire');
            if(actions?.locked?.())return;
            if(actions&&wire){
                const {from,to,sourceSide}=wire.dataset;
                const group=from.slice(7),platform=to.slice(8);
                this.showContext([
                    ['Nối thêm',()=>this.beginConnection(from,sourceSide,this.canvasPoint(x,y))],
                    ['Chỉnh sửa kết nối',()=>this.onEdgeOpen?.(group,platform)],
                    ['Xóa dây',()=>actions.removeEdge(group,platform),true],
                ],x,y,wire.querySelector('.wire-hit'));
            }else if(actions&&key?.startsWith('videos:')){
                this.select(key);
                const side=hit.closest('[data-port-side]')?.dataset.portSide||this.nearestSide(node,x,y);
                this.showContext([
                    ['Nối dây',()=>this.beginConnection(key,side,this.canvasPoint(x,y))],
                    ['Chỉnh sửa ô đăng',()=>node.onMapOpen?.()],
                    ['Xóa ô đăng',()=>actions.removeSource(key.slice(7)),true],
                ],x,y,node);
            }else if(actions&&key?.startsWith('account:')){
                this.select(key);
                this.showContext([
                    ['Quản lý tài khoản',()=>node.onMapOpen?.()],
                    ['Xóa ô nền tảng',()=>actions.removePlatform(key.slice(8)),true],
                ],x,y,node);
            }else{
                this.select(null);
                const items=[['Tạo ô đăng',()=>this.onCreate?.()]];
                if(actions)items.push(['Tạo ô nền tảng ›',()=>{
                    const available=actions.availablePlatforms();
                    const point=this.canvasPoint(x,y);
                    const choices=available.map(([platform,title])=>[title,()=>actions.addPlatform(platform,point)]);
                    if(!choices.length)choices.push(['Đã có đủ nền tảng',()=>this.viewport.focus({preventScroll:true})]);
                    choices.push(['‹ Quay lại',()=>this.openContext(this.viewport,x,y)]);
                    this.showContext(choices,x,y);
                }]);
                this.showContext(items,x,y);
            }
        }
        contextKey(event){
            if(event.key==='Escape'||event.key==='Tab'){
                this.context.hidden=true;
                (this.contextOpener?.isConnected?this.contextOpener:this.viewport).focus({preventScroll:true});
                if(event.key==='Escape')event.preventDefault();
                return;
            }
            const items=[...this.context.children],index=items.indexOf(document.activeElement);
            if(!['ArrowUp','ArrowDown','Home','End'].includes(event.key)||!items.length)return;
            event.preventDefault();
            const next=event.key==='Home'?0:event.key==='End'?items.length-1:(index+(event.key==='ArrowUp'?-1:1)+items.length)%items.length;
            items[next].focus();
        }
        addPorts(node,key,source){for(const [side,title] of Object.entries({right:'phải',left:'trái',top:'trên',bottom:'dưới'})){const port=make('button',undefined,'upload-map-port port side-'+side);port.type='button';port.dataset.portSide=side;port.dataset.portKey=key;port.dataset.portSource=String(source);port.setAttribute('aria-label',(source?'Nối từ':'Nối tới')+' cạnh '+title);port.onclick=()=>{if(this.contextActions&&!this.connection)return;if(source){if(this.connection?.key!==key||this.connection.side!==side)this.beginConnection(key,side,this.connection?.point);}else if(this.connection)this.completeConnection(key,side);else node.onMapOpen?.();};node.append(port);}}
        beginConnection(key,side,point){if(!this.nodes.has(key))return;this.connection={key,side,point};this.select(key);this.viewport.classList.add('is-connecting');this.viewport.focus({preventScroll:true});this.drawLines();}
        cancelConnection(){
            if(this.connection&&document.activeElement?.matches('[data-port-side]'))this.viewport.focus({preventScroll:true});
            this.connection=null;this.viewport.classList.remove('is-connecting');this.context.hidden=true;this.drawLines();
        }
        completeConnection(key,side){const current=this.connection;if(!current||!this.nodes.has(key))return;this.cancelConnection();this.onConnect?.(current.key.replace('videos:',''),key.replace('account:',''),{source_side:current.side,target_side:side});}
        drawLines() {
            this.lines.replaceChildren();
            const used=new Set();
            this.edges.forEach(([from,to,running])=>{
                const group=from.replace('videos:',''),platform=to.replace('account:',''),config=this.edgeSides.find(row=>row.group===group&&row.platform===platform);
                const sourceSide=config?.source_side||(this.verticalLayout?'bottom':'right');
                const targetSide=config?.target_side||(this.verticalLayout?'top':'left');
                const a=this.point(from,sourceSide),b=this.point(to,targetSide);if(!a||!b)return;
                used.add(`${from}:${sourceSide}`);used.add(`${to}:${targetSide}`);
                const line=svg('path');line.setAttribute('d',this.curve(a,b));if(running)line.classList.add('is-running');
                if(!this.onConnect){
                    const end=svg('circle');end.setAttribute('cx',b.x);end.setAttribute('cy',b.y);end.setAttribute('r','4');this.lines.append(line,end);return;
                }
                const wire=svg('g'),hit=svg('path');wire.classList.add('map-wire');
                Object.assign(wire.dataset,{from,to,sourceSide});
                if(running)wire.classList.add('is-running');
                line.classList.add('workspace-wire');
                hit.classList.add('wire-hit');hit.setAttribute('d',line.getAttribute('d'));
                hit.setAttribute('tabindex','0');hit.setAttribute('role','button');
                hit.setAttribute('aria-label','Chỉnh sửa kết nối '+platform);
                hit.onclick=()=>this.onEdgeOpen?.(group,platform);
                hit.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();this.onEdgeOpen?.(group,platform);}};
                wire.append(line,hit);this.lines.append(wire);
                const count=this.lastTargets?.filter(row=>row.platform===platform&&this.lastGroups?.find(g=>g.id===group)?.files.includes(row.filename)).length||0;
                const mid=line.getPointAtLength(line.getTotalLength()*.5),back=svg('rect'),text=svg('text');
                back.setAttribute('x',mid.x-42);back.setAttribute('y',mid.y-12);back.setAttribute('width','84');back.setAttribute('height','22');back.setAttribute('rx','6');back.classList.add('wire-label-bg');
                text.setAttribute('x',mid.x);text.setAttribute('y',mid.y+3);text.setAttribute('text-anchor','middle');text.classList.add('wire-label');text.textContent=count+' lượt đăng';wire.append(back,text);
            });
            if(this.contextActions){
                for(const port of this.viewport.querySelectorAll('[data-port-key]')){
                    const connected=used.has(`${port.dataset.portKey}:${port.dataset.portSide}`);
                    port.classList.toggle('is-connected',connected);
                    const canAttach=this.connection&&(port.dataset.portSource==='false'||port.dataset.portKey===this.connection.key);
                    port.hidden=!connected&&!canAttach;
                    port.tabIndex=canAttach?0:-1;
                }
                this.select(this.selectedKey);
            }
            this.drawDraftWire();
        }
        drawDraftWire(){
            const start=this.connection?.point&&this.point(this.connection.key,this.connection.side);
            if(!start)return;
            let line=this.lines.querySelector('.is-draft');
            if(!line){line=svg('path');line.classList.add('workspace-wire','is-draft');this.lines.append(line);}
            line.setAttribute('d',this.curve(start,this.connection.point));
        }
        pointerDown(event) {
            this.skipClick=false;
            if(this.contextActions&&(this.connection||event.target.closest('.map-wire')))return;
            const port=event.target.closest('[data-port-key]');if(!this.contextActions&&port&&port.dataset.portSource==='true'&&event.button===0){event.preventDefault();this.beginConnection(port.dataset.portKey,port.dataset.portSide);this.viewport.setPointerCapture(event.pointerId);return;}
            if(this.drag||event.button!==0||event.target.closest('button,input,select,textarea,a,label,summary,.platform-account-list'))return;
            this.userView=true;
            const node=event.target.closest('[data-map-key]'),key=node?.dataset.mapKey;
            this.drag={id:event.pointerId,key,x:event.clientX,y:event.clientY,origin:key?{...this.positions.get(key)}:{...this.view}};
            this.viewport.setPointerCapture(event.pointerId);this.viewport.classList.add('is-dragging');
            if(node){node.classList.add('is-dragging');node.focus({preventScroll:true});}else this.viewport.focus({preventScroll:true});
            event.preventDefault();
        }
        pointerMove(event) {
            if(this.connection){this.connection.point=this.canvasPoint(event.clientX,event.clientY);this.drawDraftWire();return;}
            const drag=this.drag;if(!drag||drag.id!==event.pointerId)return;
            const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
            if(Math.hypot(dx,dy)>5)drag.moved=true;
            if(drag.key){this.positions.set(drag.key,{x:drag.origin.x+dx/this.view.scale,y:drag.origin.y+dy/this.view.scale});this.place(drag.key);this.drawLines();}
            else{this.view={...this.view,x:drag.origin.x+dx,y:drag.origin.y+dy};this.applyView(false);}
        }
        finishDrag(event,cancel=false) {
            if(this.contextActions&&this.connection&&event?.type==='pointerup'){
                if(event.button!==0)return;
                const hit=document.elementFromPoint(event.clientX,event.clientY);
                const port=hit?.closest('[data-port-side]');
                if(port?.dataset.portKey===this.connection.key)return; // The source port click picks a new side.
                this.skipClick=true;
                const target=hit?.closest('[data-map-key^="account:"]');
                if(target){
                    this.completeConnection(target.dataset.mapKey,port?.dataset.portSide||this.nearestSide(target,event.clientX,event.clientY));
                }else this.cancelConnection();
                if(hit?.closest('.map-wire,button'))event.preventDefault();
                return;
            }
            if(this.connection&&event?.type==='pointerup'){const target=document.elementFromPoint(event.clientX,event.clientY)?.closest('[data-map-key^="account:"]');if(target){const hit=document.elementFromPoint(event.clientX,event.clientY)?.closest('[data-port-side]'),r=target.getBoundingClientRect(),side=hit?.dataset.portSide||[['left',Math.abs(event.clientX-r.left)],['right',Math.abs(event.clientX-r.right)],['top',Math.abs(event.clientY-r.top)],['bottom',Math.abs(event.clientY-r.bottom)]].sort((a,b)=>a[1]-b[1])[0][0];this.completeConnection(target.dataset.mapKey,side);}if(this.viewport.hasPointerCapture(event.pointerId))this.viewport.releasePointerCapture(event.pointerId);return;}
            if(cancel)this.cancelConnection();
            const drag=this.drag;if(!drag||(event&&event.pointerId!==drag.id))return;this.drag=null;
            if(cancel){if(drag.key){this.positions.set(drag.key,drag.origin);this.place(drag.key);}else this.view=drag.origin;this.applyView();}
            this.viewport.classList.remove('is-dragging');this.nodes.forEach(node=>node.classList.remove('is-dragging'));
            if(this.viewport.hasPointerCapture(drag.id))this.viewport.releasePointerCapture(drag.id);
            if(!cancel&&!drag.moved&&event?.type==='pointerup'){
                if(this.contextActions)this.select(drag.key||null);
                else if(drag.key)this.nodes.get(drag.key)?.onMapOpen?.();
            }
        }
        keyDown(event) {
            if(event.key==='Escape'&&this.connection){event.preventDefault();this.cancelConnection();return;}
            if(this.contextActions&&(event.key==='ContextMenu'||event.key==='F10'&&event.shiftKey)){
                event.preventDefault();
                if(this.connection){this.cancelConnection();return;}
                const box=event.target.getBoundingClientRect();this.openContext(event.target,box.left+10,box.top+10);return;
            }
            if(event.target.closest('button,input,select,textarea,a,summary'))return;
            if(event.key==='Escape'){this.finishDrag(null,true);return;}
            if(this.drag)return;
            const opened=event.target.closest('[data-map-key]');
            if((event.key==='Enter'||event.key===' ')&&opened?.onMapOpen){event.preventDefault();opened.onMapOpen();return;}
            if(event.key==='+'||event.key==='='){event.preventDefault();this.zoom(1.2);return;}
            if(event.key==='-'){event.preventDefault();this.zoom(1/1.2);return;}
            if(event.key==='Home'){event.preventDefault();this.fit();return;}
            const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];if(!delta)return;
            event.preventDefault();const key=event.target.closest('[data-map-key]')?.dataset.mapKey,step=event.shiftKey?48:16;
            this.userView=true;
            if(key){const p=this.positions.get(key);this.positions.set(key,{x:p.x+delta[0]*step,y:p.y+delta[1]*step});this.place(key);this.drawLines();}
            else{this.view.x+=delta[0]*step;this.view.y+=delta[1]*step;this.applyView();}
        }
    }
    window.AutoPostUploadFlowMap=UploadFlowMap;
})();
