/* Preview only: navigation never changes a video's schedule or selection. */
window.AutoPostScheduleCalendar = {
    render(container, entries) {
        container.replaceChildren();
        const sorted = [...entries].sort((a,b) => a.date.localeCompare(b.date));
        if (!sorted.length) return;
        const byDay = new Map();
        sorted.forEach(entry => {
            const key = entry.date.slice(0,10);
            if (!byDay.has(key)) byDay.set(key,[]);
            byDay.get(key).push(entry);
        });
        let selected = sorted[0].date.slice(0,10);
        let month = selected.slice(0,7);
        const firstMonth = month, lastMonth = sorted.at(-1).date.slice(0,7);
        container.classList.add('schedule-calendar');
        const header = document.createElement('div'); header.className = 'schedule-calendar-header';
        const prev = document.createElement('button'), next = document.createElement('button');
        prev.type=next.type='button'; prev.className=next.className='btn secondary';
        prev.textContent='‹'; prev.setAttribute('aria-label','Tháng trước');
        next.textContent='›'; next.setAttribute('aria-label','Tháng sau');
        const title = document.createElement('strong'); title.setAttribute('aria-live','polite');
        header.append(prev,title,next);
        const weekdays = document.createElement('div'); weekdays.className='schedule-calendar-weekdays';
        ['T2','T3','T4','T5','T6','T7','CN'].forEach(label=>{const node=document.createElement('span');node.textContent=label;weekdays.append(node);});
        const days = document.createElement('div'); days.className='schedule-calendar-days'; days.setAttribute('role','group');days.setAttribute('aria-label','Chọn ngày xem lịch');
        const details = document.createElement('section'); details.className='schedule-calendar-details';details.setAttribute('aria-live','polite');
        container.append(header,weekdays,days,details);
        function showDetails() {
            details.replaceChildren();
            const heading=document.createElement('h4');
            const items=byDay.get(selected)||[];
            heading.textContent=`${selected.split('-').reverse().join('/')} · ${items.length} video`;
            details.append(heading);
            if(!items.length) {const empty=document.createElement('p');empty.textContent='Không có video dự kiến đăng trong ngày này.';details.append(empty);}
            items.forEach(item=>{
                const row=document.createElement('div');row.className='schedule-calendar-event';
                const time=document.createElement('time');time.dateTime=item.date;time.textContent=item.date.slice(11,16);
                const name=document.createElement('span');name.textContent=item.filename;name.title=item.filename;
                row.append(time,name);details.append(row);
            });
        }
        function draw(focusDate) {
            const [year,number]=month.split('-').map(Number);
            title.textContent=`Tháng ${number}/${year}`;
            prev.disabled=month<=firstMonth;next.disabled=month>=lastMonth;
            days.replaceChildren();
            const offset=(new Date(year,number-1,1).getDay()+6)%7;
            for(let i=0;i<offset;i++) {const spacer=document.createElement('span');spacer.setAttribute('aria-hidden','true');days.append(spacer);}
            for(let day=1;day<=new Date(year,number,0).getDate();day++) {
                const iso=`${month}-${String(day).padStart(2,'0')}`,items=byDay.get(iso)||[];
                const button=document.createElement('button');button.type='button';button.className='schedule-calendar-day';button.dataset.date=iso;
                button.dataset.hasVideos=String(items.length>0);button.setAttribute('aria-pressed',String(iso===selected));
                button.setAttribute('aria-label',`${day}/${number}/${year}: ${items.length} video`);
                const numeral=document.createElement('span');numeral.textContent=String(day);button.append(numeral);
                if(items.length) {const count=document.createElement('small');count.textContent=String(items.length);button.append(count);}
                button.addEventListener('click',()=>{selected=iso;draw(iso);});days.append(button);
            }
            showDetails();
            if(focusDate) days.querySelector(`[data-date="${focusDate}"]`)?.focus({preventScroll:true});
        }
        function move(delta) {
            const [year,number]=month.split('-').map(Number),date=new Date(year,number-1+delta,1);
            month=`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}`;
            selected=sorted.find(item=>item.date.startsWith(month))?.date.slice(0,10)||month+'-01';
            draw();const navigation=delta<0?prev:next;
            (navigation.disabled ? days.querySelector(`[data-date="${selected}"]`) : navigation)?.focus({preventScroll:true});
        }
        prev.addEventListener('click',()=>move(-1));next.addEventListener('click',()=>move(1));draw();
    },
};
