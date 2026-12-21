(async () => {
  const time = document.querySelector('#snapshot time');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 6000);
  try {
    // Pages serves the HTML from main. Read the current data through GitHub's
    // raw endpoint so a workflow commit does not need to trigger a Pages build.
    const response = await fetch(
      'https://raw.githubusercontent.com/Cloudyamred/Ayarikapi/main/profile-snapshot.json',
      { signal: controller.signal }
    );
    if (!response.ok) return;
    const snapshot = await response.json();
    const dates = [];
    for (const platform of ['youtube', 'tiktok', 'instagram']) {
      const count = document.querySelector(`[data-platform="${platform}"] .count strong`);
      const item = snapshot[platform];
      const observed = new Date(item?.date + 'T00:00:00Z');
      if (!count || typeof item?.count !== 'string' ||
          !/^[1-9]\d{0,2}(?:\.\d)?[KMB]$|^[1-9]\d{0,2}$/.test(item.count) ||
          !/^\d{4}-\d{2}-\d{2}$/.test(item.date) || Number.isNaN(observed.getTime())) continue;
      count.textContent = item.count;
      dates.push(item.date);
    }
    if (time && dates.length === 3) {
      const oldest = dates.sort()[0];
      time.dateTime = oldest;
      time.textContent = new Intl.DateTimeFormat('en-GB', {
        day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'
      }).format(new Date(oldest + 'T00:00:00Z'));
    }
  } catch {
    // Keep the counts in the page when the scheduled snapshot is unavailable.
  } finally {
    clearTimeout(timeout);
  }
})();
