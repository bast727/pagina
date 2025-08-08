document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('schedule-form');
    const storageKey = 'schedule';
    const days = ['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'];

    const schedule = JSON.parse(localStorage.getItem(storageKey)) || {};

    function render(){
        days.forEach(day => {
            const list = document.getElementById(`list-${day}`);
            list.innerHTML = '';
            (schedule[day] || []).forEach(item => {
                const li = document.createElement('li');
                li.textContent = `${item.time} - ${item.subject}`;
                list.appendChild(li);
            });
        });
    }

    form.addEventListener('submit', e => {
        e.preventDefault();
        const subject = document.getElementById('subject').value.trim();
        const day = document.getElementById('day').value;
        const time = document.getElementById('time').value;
        if (!schedule[day]) schedule[day] = [];
        schedule[day].push({subject, time});
        localStorage.setItem(storageKey, JSON.stringify(schedule));
        form.reset();
        render();
    });

    render();
});
