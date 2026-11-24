/* Pure scheduling calculations: does not post, save or mutate the DOM. */
(function (root) {
    'use strict';
    function localValue(date) {
        const d = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
        return d.toISOString().slice(0, 16);
    }
    function positiveInt(value, label, max = 1000) {
        const number = Number(value);
        if (!Number.isInteger(number) || number < 1 || number > max) throw new Error(label + ' phải là số nguyên từ 1 đến ' + max + '.');
        return number;
    }
    function generate(config, count) {
        if (!Number.isSafeInteger(count) || count < 0 || count > 5000) throw new Error('Số video không hợp lệ.');
        const start = new Date(config.start);
        if (!Number.isFinite(start.getTime())) throw new Error('Vui lòng chọn ngày giờ bắt đầu.');
        const output = [];
        const mode = config.mode || 'interval';
        let slots = [];
        if (mode === 'slots') {
            slots = String(config.slots || '').split(',').map(x => x.trim());
            if (!slots.length || slots.length > 24 || slots.some(x => !/^([01]\d|2[0-3]):[0-5]\d$/.test(x))) {
                throw new Error('Khung giờ phải có dạng HH:MM, cách nhau bằng dấu phẩy (tối đa 24).');
            }
            slots = [...new Set(slots)].sort();
            if (!slots.length) throw new Error('Cần ít nhất một khung giờ.');
        }
        const interval = positiveInt(config.interval ?? 1, 'Khoảng cách', mode === 'interval' ? 10080 : 30);
        const groupSize = mode === 'groups' ? positiveInt(config.groupSize, 'Số video mỗi nhóm', 100) : 1;
        const groupGap = mode === 'groups' ? positiveInt(config.groupGap, 'Khoảng cách trong nhóm', 23) : 1;
        const groupDays = mode === 'groups' ? positiveInt(config.groupDays, 'Khoảng cách giữa nhóm', 30) : 1;
        if (!['interval', 'groups', 'slots'].includes(mode)) throw new Error('Chế độ lịch không hợp lệ.');
        for (let index = 0; index < count; index++) {
            let target;
            if (mode === 'interval') {
                const multiplier = config.unit === 'minutes' ? 60000 : config.unit === 'hours' ? 3600000 : 86400000;
                target = new Date(start.getTime() + index * interval * multiplier);
            } else if (mode === 'groups') {
                target = new Date(start);
                target.setDate(start.getDate() + Math.floor(index / groupSize) * groupDays);
                target.setHours(target.getHours() + (index % groupSize) * groupGap);
            } else {
                const nth = index;
                const candidates = slots.map(x => {
                    const date = new Date(start);
                    const [hh, mm] = x.split(':').map(Number);
                    date.setHours(hh, mm, 0, 0);
                    return date;
                }).filter(date => date >= start);
                // First day may have fewer available slots than later days.
                if (nth < candidates.length) target = candidates[nth];
                else {
                    const position = nth - candidates.length;
                    target = new Date(start);
                    target.setDate(start.getDate() + 1 + Math.floor(position / slots.length));
                    const [hh, mm] = slots[position % slots.length].split(':').map(Number);
                    target.setHours(hh, mm, 0, 0);
                }
            }
            output.push(localValue(target));
        }
        return output;
    }
    const api = { generate };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    root.SchedulePlanner = api;
})(typeof window !== 'undefined' ? window : globalThis);
