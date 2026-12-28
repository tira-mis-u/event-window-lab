/* Domain registry — lớp duy nhất mà desktop shell biết về các "chủ đề".
 *
 * Server khai báo chủ đề trong server/domains/<id>/manifest.py rồi trả về qua /api/domains.
 * Ở client, mỗi domain chỉ cần map id cửa sổ -> hàm mở cửa sổ tương ứng.
 * Thêm chủ đề mới: thêm manifest (server) + static/domains/<id>/*.js và 1 dòng trong OPENERS.
 */
const Domains = (() => {
  let list = [];
  let multi = false;

  /* id cửa sổ (theo manifest) -> hàm mở thật ở client */
  const OPENERS = {
    evtx: {
      ev: () => openEventViewer(),
      explorer: () => openExplorer(),
    },
    disk: {},
  };

  /* công cụ dùng chung cho mọi chủ đề (không thuộc riêng domain nào) */
  const TOOLS = [
    { icon: 'i-mission', label: 'Lab Missions', key: 'tools.missions', action: () => openMissions() },
    { icon: 'i-flag', label: 'CTF ghép flag', key: 'tools.ctf', action: () => openCtf() },
    { icon: 'i-matrix', label: 'ATT&CK Matrix', key: 'tools.matrix', action: () => openMatrix() },
    { icon: 'i-cmd', label: 'Lệnh EVTX', key: 'tools.cookbook', action: () => openCookbook() },
    { icon: 'i-cheat', label: 'CLI Cheatsheet', key: 'tools.cheat', action: () => openCheatsheet() },
    { icon: 'i-ps', label: 'Windows PowerShell', key: 'tools.ps', action: () => openTerminal('ps') },
    { icon: 'i-term', label: 'Linux shell', key: 'tools.bash', action: () => openTerminal('bash') },
    { icon: 'i-help', label: 'Hướng dẫn', key: 'tools.readme', action: () => openReadme() },
  ];

  async function load() {
    try {
      const r = await fetch('/api/domains', { cache: 'no-store' });
      const d = await r.json();
      list = (d.domains || []).sort((a, b) => (a.order || 50) - (b.order || 50));
      multi = !!d.multi;
    } catch (e) {
      /* backend cũ / lỗi mạng: vẫn phải chạy được lab */
      list = [{ id: 'evtx', label: 'Windows Event Log', short: 'EVTX', icon: 'i-eventvwr',
                accent: '#0a63b0', enabled: true, windows: [{ id: 'ev', label: 'Event Viewer', icon: 'i-eventvwr' }] }];
      multi = false;
    }
    if (multi) document.body.classList.add('multi-domain');
    list.forEach((d) => {
      if (d.accent) document.documentElement.style.setProperty('--accent-' + d.id, d.accent);
    });
    return list;
  }

  const enabled = () => list.filter((d) => d.enabled);
  const get = (id) => list.find((d) => d.id === id) || null;

  /* icon desktop của 1 domain: chỉ những cửa sổ đã có opener ở client */
  function iconsOf(id) {
    const d = get(id);
    if (!d || !d.enabled) return [];
    const map = OPENERS[id] || {};
    return (d.windows || [])
      .filter((w) => map[w.id])
      .map((w) => ({ icon: w.icon || d.icon, label: w.label, key: id + '.' + w.id, domain: id, action: map[w.id] }));
  }

  /* mở cửa sổ đầu tiên của domain (dùng cho launcher) */
  function openFirst(id) {
    const ic = iconsOf(id);
    if (ic.length) return ic[0].action();
    WM.toast('Module <b>' + esc((get(id) || {}).label || id) + '</b> chưa có màn hình nào.');
  }

  return { load, enabled, get, iconsOf, openFirst, tools: () => TOOLS,
           list: () => list, get multi() { return multi; } };
})();
