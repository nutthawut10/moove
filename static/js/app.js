/* ═══════════════════════════════════════════════════════════════
   Moove — Client-side JavaScript
   ═══════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
    updateCartCount();
    initQuantitySelectors();
    initFlashDismiss();
});


/* ── Cart Count ─────────────────────────────────────────────── */
function updateCartCount() {
    const badge = document.getElementById('cart-count');
    if (!badge) return;

    fetch('/cart/count')
        .then(r => r.json())
        .then(data => {
            if (data.count > 0) {
                badge.textContent = data.count;
                badge.style.display = 'inline';
            } else {
                badge.style.display = 'none';
            }
        })
        .catch(() => {});
}


/* ── Quantity Selectors ─────────────────────────────────────── */
function initQuantitySelectors() {
    document.querySelectorAll('.qty-selector').forEach(sel => {
        const input = sel.querySelector('input');
        const min = parseInt(input.min) || 1;
        const max = parseInt(input.max) || 999;

        const step = parseInt(input.step) || 1;

        sel.querySelector('.qty-minus')?.addEventListener('click', () => {
            const v = parseInt(input.value) || step;
            if (v > min) {
                input.value = v - step;
                input.dispatchEvent(new Event('change'));
            }
        });

        sel.querySelector('.qty-plus')?.addEventListener('click', () => {
            const v = parseInt(input.value) || step;
            if (v + step <= max) {
                input.value = v + step;
                input.dispatchEvent(new Event('change'));
            }
        });
    });
}


/* ── Flash auto-dismiss ─────────────────────────────────────── */
function initFlashDismiss() {
    document.querySelectorAll('.alert-dismissible').forEach(alert => {
        setTimeout(() => {
            alert.style.transition = 'opacity .4s ease';
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 400);
        }, 4000);
    });
}


/* ── Add to cart with animation ─────────────────────────────── */
function addToCart(productId, btn) {
    const form = btn.closest('form');
    if (form) {
        btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
        btn.disabled = true;
        form.submit();
    }
}


/* ── Admin: Charts & Analytics ──────────────────────────────── */
let currentPeriod = '7d';

function setDashboardPeriod(period) {
    currentPeriod = period;
    
    // Update button states
    document.querySelectorAll('.filter-group .btn').forEach(btn => btn.classList.remove('active'));
    const activeBtn = document.getElementById(`btn-${period}`);
    if(activeBtn) activeBtn.classList.add('active');
    
    // Update label texts
    const labels = {
        'today': 'วันนี้', '7d': '7 วัน', '30d': '30 วัน', 
        'this_month': 'เดือนนี้', 'this_year': 'ปีนี้', 'all': 'ทั้งหมด'
    };
    const labelText = `(${labels[period] || period})`;
    if(document.getElementById('kpi-period-1')) document.getElementById('kpi-period-1').textContent = labelText;
    if(document.getElementById('kpi-period-2')) document.getElementById('kpi-period-2').textContent = labelText;
    
    loadDashboardCharts(period);
}

function loadDashboardCharts(period) {
    fetch(`/admin/api/sales-data?period=${period}`)
        .then(r => r.json())
        .then(data => {
            // Update KPIs
            if(data.kpis) {
                const kpiRevenue = document.getElementById('kpi-revenue');
                const kpiOrders = document.getElementById('kpi-orders');
                const kpiAov = document.getElementById('kpi-aov');
                
                if(kpiRevenue) kpiRevenue.textContent = `฿${data.kpis.revenue.toLocaleString('en-US', {minimumFractionDigits: 0, maximumFractionDigits: 0})}`;
                if(kpiOrders) kpiOrders.textContent = data.kpis.orders.toLocaleString('en-US');
                if(kpiAov) kpiAov.textContent = `฿${data.kpis.aov.toLocaleString('en-US', {minimumFractionDigits: 0, maximumFractionDigits: 0})}`;
            }
            
            renderSalesChart(data.daily, period);
            renderFlavorChart(data.flavors);
        })
        .catch(e => console.error('Chart error:', e));
}

function renderSalesChart(daily, period) {
    const ctx = document.getElementById('salesChart');
    if (!ctx) return;

    if (window._salesChart) window._salesChart.destroy();
    
    // Determine format based on period
    let formatLabel = (d) => {
        if(period === 'today') return d; // HH:00
        if(period === 'this_year' || period === 'all') return d; // YYYY-MM
        const dt = new Date(d);
        return dt.toLocaleDateString('th-TH', {day: 'numeric', month: 'short'});
    };

    const gradient = ctx.getContext('2d').createLinearGradient(0, 0, 0, 400);
    gradient.addColorStop(0, 'rgba(59, 130, 246, 0.5)');
    gradient.addColorStop(1, 'rgba(59, 130, 246, 0.0)');

    window._salesChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: daily.map(d => formatLabel(d.day)),
            datasets: [{
                label: 'ยอดขาย (บาท)',
                data: daily.map(d => d.total),
                backgroundColor: gradient,
                borderColor: '#3B82F6',
                borderWidth: 3,
                pointBackgroundColor: '#ffffff',
                pointBorderColor: '#3B82F6',
                pointBorderWidth: 2,
                pointRadius: 4,
                pointHoverRadius: 6,
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return `ยอดขาย: ฿${context.raw.toLocaleString()}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(150, 150, 150, 0.1)' },
                    ticks: { 
                        color: '#94a3b8', font: { family: 'Prompt' },
                        callback: function(value) { return '฿' + value.toLocaleString(); }
                    }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8', font: { family: 'Prompt' } }
                }
            },
            // Power BI cross-highlight effect mockup (visual only for now)
            onHover: (event, elements) => {
                event.native.target.style.cursor = elements[0] ? 'pointer' : 'default';
            }
        }
    });
}

function renderFlavorChart(flavors) {
    const ctx = document.getElementById('flavorChart');
    if (!ctx) return;

    if (window._flavorChart) window._flavorChart.destroy();

    window._flavorChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: flavors.map(f => f.name),
            datasets: [{
                data: flavors.map(f => f.qty),
                backgroundColor: flavors.map(f => f.color || '#CCC'),
                borderWidth: 2,
                borderColor: 'var(--bg-card)',
                hoverOffset: 10
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        color: 'var(--text-muted)',
                        padding: 16,
                        usePointStyle: true,
                        font: { family: 'Prompt', size: 12 }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return ` ${context.label}: ${context.raw} ขวด`;
                        }
                    }
                }
            },
            cutout: '65%',
            onHover: (event, elements) => {
                event.native.target.style.cursor = elements[0] ? 'pointer' : 'default';
            }
        }
    });
}
