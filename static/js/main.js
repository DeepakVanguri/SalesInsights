document.addEventListener('DOMContentLoaded', () => {

    // ── Scroll Animations ────────────────────────────────
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(e => { if (e.isIntersecting) e.target.classList.add('visible'); });
    }, { threshold: 0.1 });
    document.querySelectorAll('.fade-up').forEach(el => observer.observe(el));

    // ── Upload Modal ─────────────────────────────────────
    const modal = document.getElementById('uploadModal');
    const form = document.getElementById('uploadForm');
    const singleForm = document.getElementById('singleUploadForm');
    const submitBtn = document.getElementById('submitBtn');
    const singleSubmitBtn = document.getElementById('singleSubmitBtn');

    function openModal() { if (modal) modal.style.display = 'flex'; }
    function closeModal() { if (modal) modal.style.display = 'none'; }

    document.querySelectorAll('#openUploadModal, #openUploadModal2, #openUploadModal3, #openUploadModal4').forEach(btn => {
        if (btn) btn.addEventListener('click', openModal);
    });
    const closeBtn = document.getElementById('closeModal');
    if (closeBtn) closeBtn.addEventListener('click', closeModal);
    if (modal) modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });

    // ── Tab Switching ────────────────────────────────────
    const tabSingle = document.getElementById('tabSingle');
    const tabMultiple = document.getElementById('tabMultiple');

    if (tabSingle && tabMultiple) {
        tabSingle.addEventListener('click', () => {
            tabSingle.style.background = 'var(--primary)';
            tabSingle.style.color = '#fff';
            tabMultiple.style.background = 'var(--surface)';
            tabMultiple.style.color = 'var(--text-muted)';
            if (singleForm) singleForm.style.display = 'block';
            if (form) form.style.display = 'none';
        });
        tabMultiple.addEventListener('click', () => {
            tabMultiple.style.background = 'var(--primary)';
            tabMultiple.style.color = '#fff';
            tabSingle.style.background = 'var(--surface)';
            tabSingle.style.color = 'var(--text-muted)';
            if (form) form.style.display = 'block';
            if (singleForm) singleForm.style.display = 'none';
        });
    }

    // ── Single CSV Upload Handler ────────────────────────
    if (singleForm) {
        singleForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const f = document.getElementById('salesFile').files[0];
            if (!f) { alert('Please select a CSV file.'); return; }

            singleSubmitBtn.textContent = 'Processing...';
            singleSubmitBtn.disabled = true;

            const fd = new FormData();
            fd.append('sales_file', f);

            try {
                const res = await fetch('/api/upload-single', { method: 'POST', body: fd });
                const data = await res.json();
                if (data.success) {
                    closeModal();
                    window.location.href = '/dashboard';
                } else {
                    alert('Pipeline error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                alert('Connection error. Is the server running?');
            } finally {
                singleSubmitBtn.textContent = 'Execute Pipeline';
                singleSubmitBtn.disabled = false;
                singleForm.reset();
            }
        });
    }

    // ── Three CSV Upload Handler ─────────────────────────
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const o = document.getElementById('ordersFile').files[0];
            const c = document.getElementById('customersFile').files[0];
            const p = document.getElementById('productsFile').files[0];
            if (!o || !c || !p) { alert('Please select all three CSV files.'); return; }

            submitBtn.textContent = 'Processing...';
            submitBtn.disabled = true;

            const fd = new FormData();
            fd.append('orders_file', o);
            fd.append('customers_file', c);
            fd.append('products_file', p);

            try {
                const res = await fetch('/api/upload', { method: 'POST', body: fd });
                const data = await res.json();
                if (data.success) {
                    closeModal();
                    window.location.href = '/dashboard';
                } else {
                    alert('Pipeline error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                alert('Connection error. Is the server running?');
            } finally {
                submitBtn.textContent = 'Execute Pipeline';
                submitBtn.disabled = false;
                form.reset();
            }
        });
    }

    // ── Chart.js Config ──────────────────────────────────
    if (typeof Chart !== 'undefined') {
        Chart.defaults.color = '#5E6C84';
        Chart.defaults.borderColor = '#EBECF0';
        Chart.defaults.font.family = "'Inter', sans-serif";
        Chart.defaults.font.size = 12;
    }

    const COLORS = {
        navy: '#1B365D',
        blue: '#0052CC',
        teal: '#0B6E63',
        green: '#36B37E',
        purple: '#6554C0',
        amber: '#FF991F',
        blueBg: 'rgba(0,82,204,0.08)',
    };

    const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });

    let charts = {};
    function destroyCharts() {
        Object.values(charts).forEach(c => { if (c) c.destroy(); });
        charts = {};
    }

    // ── Dashboard: Load Data ─────────────────────────────
    async function loadDashboard(category, region) {
        const q = new URLSearchParams();
        if (category && category !== 'All') q.set('category', category);
        if (region && region !== 'All') q.set('region', region);
        const qs = q.toString() ? '?' + q.toString() : '';

        try {
            const [metricsRes, chartsRes, sampleRes] = await Promise.all([
                fetch('/api/metrics' + qs),
                fetch('/api/charts' + qs),
                fetch('/api/sample')
            ]);
            const metrics = await metricsRes.json();
            const chartsData = await chartsRes.json();
            const sample = await sampleRes.json();

            // Check if there's actually data
            const hasData = metrics.totalOrders > 0;
            const emptyEl = document.getElementById('emptyState');
            const dashContent = document.getElementById('dashboardContent');

            if (!hasData) {
                if (emptyEl) emptyEl.style.display = 'block';
                if (dashContent) dashContent.style.display = 'none';
                return;
            }

            // Hide empty state, show content
            if (emptyEl) emptyEl.style.display = 'none';
            if (dashContent) dashContent.style.display = 'block';

            // KPIs
            setKPI('kpiRevenue', currency.format(metrics.totalRevenue || 0));
            setKPI('kpiOrders', (metrics.totalOrders || 0).toLocaleString());
            setKPI('kpiProfit', currency.format(metrics.totalProfit || 0));
            setKPI('kpiAOV', currency.format(metrics.avgOrderValue || 0));

            // Sample
            const sampleEl = document.getElementById('sampleJson');
            if (sampleEl) sampleEl.textContent = JSON.stringify(sample, null, 2);

            // Charts
            destroyCharts();
            charts.trend = renderLineChart('chartTrend', chartsData.monthlyTrends, 'Revenue', COLORS.blue);
            charts.products = renderBarChart('chartProducts', chartsData.topProducts, 'Revenue', COLORS.navy);
            charts.customers = renderBarChart('chartCustomers', chartsData.topCustomers, 'Revenue', COLORS.teal, true);
            charts.region = renderDoughnutChart('chartRegion', chartsData.salesByRegion);
            charts.category = renderBarChart('chartCategory', chartsData.revenueByCategory, 'Revenue', COLORS.blue);

        } catch (err) {
            console.error('Dashboard load error:', err);
        }
    }

    function setKPI(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    // ── Chart Renderers ──────────────────────────────────
    function renderLineChart(id, data, label, color) {
        const el = document.getElementById(id);
        if (!el || !data.labels.length) return null;
        const ctx = el.getContext('2d');
        const gradient = ctx.createLinearGradient(0, 0, 0, 260);
        gradient.addColorStop(0, color + '22');
        gradient.addColorStop(1, color + '02');
        return new Chart(el, {
            type: 'line',
            data: {
                labels: data.labels,
                datasets: [{
                    label, data: data.data,
                    borderColor: color, backgroundColor: gradient,
                    borderWidth: 2.5, fill: true, tension: 0.35,
                    pointBackgroundColor: '#fff', pointBorderColor: color,
                    pointBorderWidth: 2, pointRadius: 4, pointHoverRadius: 6
                }]
            },
            options: chartOptions(true)
        });
    }

    function renderBarChart(id, data, label, color, horizontal) {
        const el = document.getElementById(id);
        if (!el || !data.labels.length) return null;
        return new Chart(el, {
            type: 'bar',
            data: {
                labels: data.labels,
                datasets: [{ label, data: data.data, backgroundColor: color, borderRadius: 4, maxBarThickness: 40 }]
            },
            options: chartOptions(false, horizontal)
        });
    }

    function renderDoughnutChart(id, data) {
        const el = document.getElementById(id);
        if (!el || !data.labels.length) return null;
        return new Chart(el, {
            type: 'doughnut',
            data: {
                labels: data.labels,
                datasets: [{
                    data: data.data,
                    backgroundColor: [COLORS.navy, COLORS.blue, COLORS.teal, COLORS.green, COLORS.amber, COLORS.purple],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true, maintainAspectRatio: false, cutout: '65%',
                plugins: {
                    legend: { position: 'bottom', labels: { padding: 16 } },
                    tooltip: { callbacks: { label: ctx => ctx.label + ': ' + currency.format(ctx.parsed) } }
                }
            }
        });
    }

    function chartOptions(showScale, horizontal) {
        return {
            responsive: true, maintainAspectRatio: false,
            indexAxis: horizontal ? 'y' : 'x',
            scales: showScale || !horizontal ? {
                y: { beginAtZero: true, ticks: { callback: v => currency.format(v) }, grid: { color: '#EBECF0' } },
                x: { grid: { display: false } }
            } : {
                x: { beginAtZero: true, ticks: { callback: v => currency.format(v) }, grid: { color: '#EBECF0' } },
                y: { grid: { display: false } }
            },
            plugins: {
                legend: { display: false },
                tooltip: { callbacks: { label: ctx => currency.format(ctx.parsed.y || ctx.parsed.x || ctx.parsed) } }
            }
        };
    }

    // ── Dashboard: Filters ───────────────────────────────
    const catFilter = document.getElementById('filterCategory');
    const regFilter = document.getElementById('filterRegion');

    if (catFilter && regFilter) {
        fetch('/api/filters').then(r => r.json()).then(data => {
            data.categories.forEach(c => { catFilter.add(new Option(c, c)); });
            data.regions.forEach(r => { regFilter.add(new Option(r, r)); });
        });
        catFilter.addEventListener('change', () => loadDashboard(catFilter.value, regFilter.value));
        regFilter.addEventListener('change', () => loadDashboard(catFilter.value, regFilter.value));
    }

    // Auto-load dashboard if on dashboard page
    if (document.getElementById('chartTrend')) {
        loadDashboard('All', 'All');
    }

    // ── Explorer: Tab Loading ────────────────────────────
    const tabBtns = document.querySelectorAll('.tab-btn');
    if (tabBtns.length) {
        tabBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                tabBtns.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                loadSchemaTable(btn.dataset.table);
            });
        });
        // Load first tab
        loadSchemaTable('fact_sales');
    }

    async function loadSchemaTable(tableName) {
        const tableWrap = document.getElementById('schemaTableBody');
        const headWrap = document.getElementById('schemaTableHead');
        if (!tableWrap || !headWrap) return;

        tableWrap.innerHTML = '<tr><td colspan="20" style="text-align:center;padding:40px;color:var(--text-muted);">Loading...</td></tr>';
        headWrap.innerHTML = '';

        try {
            const res = await fetch('/api/schema/' + tableName);
            const data = await res.json();

            if (!data.columns || !data.columns.length) {
                tableWrap.innerHTML = '<tr><td colspan="20" class="empty-state"><p>No data yet. Upload CSV files to populate.</p></td></tr>';
                return;
            }

            headWrap.innerHTML = data.columns.map(c => '<th>' + c + '</th>').join('');
            tableWrap.innerHTML = data.rows.map(row =>
                '<tr>' + row.map(cell => '<td>' + (cell === null ? '—' : cell) + '</td>').join('') + '</tr>'
            ).join('');
        } catch (err) {
            tableWrap.innerHTML = '<tr><td colspan="20" style="text-align:center;padding:40px;color:var(--danger);">Error loading data</td></tr>';
        }
    }
});
