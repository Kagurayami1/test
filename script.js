document.addEventListener('DOMContentLoaded', () => {
    // Update time in header
    const timeElement = document.getElementById('current-time');
    
    function updateTime() {
        const now = new Date();
        const str = now.getFullYear() + '-' + 
            String(now.getMonth() + 1).padStart(2, '0') + '-' + 
            String(now.getDate()).padStart(2, '0') + ' ' + 
            String(now.getHours()).padStart(2, '0') + ':' + 
            String(now.getMinutes()).padStart(2, '0') + ':' + 
            String(now.getSeconds()).padStart(2, '0');
        if (timeElement) timeElement.textContent = str;
    }
    
    setInterval(updateTime, 1000);
    updateTime();

    // Tab switching in bottom panel
    const tabs = document.querySelectorAll('.bottom-tabs .tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            // We could switch log content here based on tab selection
        });
    });

    // Row selection in weld list
    const rows = document.querySelectorAll('.weld-table tbody tr');
    rows.forEach(row => {
        row.addEventListener('click', (e) => {
            if (e.target.tagName !== 'INPUT') {
                rows.forEach(r => r.classList.remove('active-row'));
                row.classList.add('active-row');
            }
        });
    });

    // Toolbar item active toggle
    const toolbarItems = document.querySelectorAll('.toolbar-item');
    toolbarItems.forEach(item => {
        item.addEventListener('click', () => {
            // simple toggle effect for demo
            if(item.classList.contains('active-green')) {
                item.classList.remove('active-green');
            } else {
                // optional: add logic to handle specific tools
            }
        });
    });
});
