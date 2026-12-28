// Public questionnaire URL. Responses are stored privately in Tencent Questionnaire.
window.WEDDING_CONFIG = { rsvpEndpoint: '', backupForm: '' };

if (location.hostname.endsWith('.github.io')) {
  const surveyUrl = 'https://wj.qq.com/s2/29224061/stob/';
  const ownerUrl = 'https://wj.qq.com/stat/1/overview?sid=29224061&org=60064865737';
  window.WEDDING_CONFIG.backupForm = surveyUrl;
  document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('rsvpForm');
    if (!form) return;
    const link = document.createElement('a');
    link.href = surveyUrl;
    link.id = 'tencentRsvpLink';
    link.className = 'primary-btn';
    link.style.cssText = 'display:block;box-sizing:border-box;text-align:center;text-decoration:none;';
    const note = document.createElement('p');
    note.className = 'direct-note';
    const updateLanguage = () => {
      const en = document.documentElement.lang === 'en';
      link.textContent = en ? 'Open Wedding RSVP' : '填写婚礼回执 · RSVP';
      note.textContent = en ? 'Bilingual questionnaire · No account needed to reply.' : '中英双语问卷 · 无需登录即可填写。';
    };
    form.style.setProperty('display', 'none', 'important');
    form.after(link, note);
    updateLanguage();
    new MutationObserver(updateLanguage).observe(document.documentElement, {attributes: true, attributeFilter: ['lang']});
    const admin = document.getElementById('adminLink');
    if (admin) {
      admin.href = ownerUrl;
      admin.textContent = '腾讯问卷 · RSVP 回复管理 →';
      admin.classList.remove('hidden');
    }
  });
}
