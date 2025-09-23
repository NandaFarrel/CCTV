document.addEventListener("DOMContentLoaded", function() {
    // Dapatkan semua elemen yang mungkin ada di halaman
    const videoFeedImg = document.getElementById('video-feed-img');
    
    // Elemen di halaman Statistics
    const totalDetectionsTextLarge = document.getElementById('total-detections');
    const chartCanvas = document.getElementById('detectionTrendChart');

    // Elemen di halaman Video Feeds
    const statusCard = document.getElementById('status-card');
    const statusText = document.getElementById('status-text');
    const statusIcon = document.getElementById('status-icon');
    const humanCountText = document.getElementById('human-count');
    const totalDetectionsTextSmall = document.getElementById('total-detections-small');
    const videoStatusTag = document.getElementById('video-status-tag');

    // Atur sumber video jika elemennya ada di halaman ini
    if (videoFeedImg) {
        videoFeedImg.src = "/video_feed";
    }

    // Buat koneksi WebSocket
    const ws = new WebSocket(`ws://${window.location.host}/stats_feed`);

    ws.onmessage = function(event) {
        const data = JSON.parse(event.data);

        // Update elemen di halaman Statistics jika ada
        if (totalDetectionsTextLarge) {
            totalDetectionsTextLarge.textContent = data.total_detections;
        }

        // Update elemen di halaman Video Feeds jika ada
        if (humanCountText) {
            humanCountText.textContent = data.human_count;
        }
        if (totalDetectionsTextSmall) {
            totalDetectionsTextSmall.textContent = data.total_detections;
        }
        if (statusText) {
            statusText.textContent = data.room_status;
        }
        if (videoStatusTag) {
            videoStatusTag.textContent = data.room_status;
        }
        
        // Update warna dan ikon berdasarkan status
        if (data.room_status === "CLEAR") {
            if (statusCard) statusCard.className = 'stat-card clear';
            if (statusIcon) statusIcon.className = 'fas fa-check-circle';
            if (videoStatusTag) videoStatusTag.className = 'tag status-clear';
        } else {
            if (statusCard) statusCard.className = 'stat-card not-clear';
            if (statusIcon) statusIcon.className = 'fas fa-exclamation-triangle';
            if (videoStatusTag) videoStatusTag.className = 'tag status-not-clear';
        }
    };

    ws.onclose = function() {
        console.log("Koneksi WebSocket terputus.");
    };

    // --- Logika untuk Grafik Detection Trends ---
    let trendChart; // Variabel untuk menyimpan instance grafik

    async function fetchAndUpdateChart() {
        // Hanya jalankan jika elemen canvas ada di halaman ini
        if (!chartCanvas) return;

        try {
            const response = await fetch('/api/detection_trends');
            const chartData = await response.json();

            const ctx = chartCanvas.getContext('2d');

            // Hancurkan grafik lama jika ada, untuk menggambar yang baru
            if (trendChart) {
                trendChart.destroy();
            }

            trendChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: chartData.labels,
                    datasets: [{
                        label: 'Detections per Hour',
                        data: chartData.data,
                        backgroundColor: 'rgba(130, 80, 223, 0.6)', // Warna ungu
                        borderColor: 'rgba(130, 80, 223, 1)',
                        borderWidth: 1,
                        borderRadius: 4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: { color: '#8b949e' },
                            grid: { color: '#30363d' }
                        },
                        x: {
                            ticks: { color: '#8b949e' },
                            grid: { display: false }
                        }
                    },
                    plugins: {
                        legend: {
                            display: false // Sembunyikan legenda
                        }
                    }
                }
            });

        } catch (error) {
            console.error("Gagal mengambil data grafik:", error);
        }
    }

    // Panggil fungsi pertama kali saat halaman dimuat
    fetchAndUpdateChart();

    // Atur agar fungsi dipanggil setiap 60 detik (60000 milidetik)
    setInterval(fetchAndUpdateChart, 60000);
});