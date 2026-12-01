/* PROMPTFINISHER first-party cookie information, not a consent grant.
 * No optional services are registered. Never interpret acknowledgement as consent.
 */
(() => {
  'use strict';
  const KEY = 'pf_cookie_notice_v1';
  const MAX_AGE = 180 * 24 * 60 * 60;
  const COPY = {
    de:['Cookies und Datenschutz','Wir verwenden technisch notwendige Cookies für Sicherheit, Anmeldung und Einstellungen. Optionale Analyse- und Marketing-Cookies sind nicht aktiviert.','Verstanden','Cookie-Details','Datenschutzerklärung','Dieser Hinweis speichert nur Ihre Bestätigung für 180 Tage. Sie erteilen damit keine Einwilligung in Tracking.','Sprache: 365 Tage; Sitzung: standardmäßig 8 Stunden; Gerätebindung (Pro): 400 Tage; CSRF-Schutz: technisch erforderlich.'],
    en:['Cookies and privacy','We use essential cookies for security, sign-in and preferences. Optional analytics and marketing cookies are not enabled.','Understood','Cookie details','Privacy notice','This notice stores only your acknowledgement for 180 days. It does not grant consent to tracking.','Language: 365 days; session: 8 hours by default; device binding (Pro): 400 days; CSRF protection: technically necessary.'],
    es:['Cookies y privacidad','Utilizamos cookies necesarias para la seguridad, el inicio de sesión y las preferencias. Las cookies opcionales de análisis y marketing no están activadas.','Entendido','Detalles de cookies','Política de privacidad','Este aviso guarda solo su confirmación durante 180 días. No implica consentimiento para el seguimiento.','Idioma: 365 días; sesión: 8 horas por defecto; vinculación del dispositivo (Pro): 400 días; protección CSRF: necesaria.'],
    pt:['Cookies e privacidade','Utilizamos cookies essenciais para segurança, início de sessão e preferências. Os cookies opcionais de análise e marketing não estão ativos.','Compreendido','Detalhes dos cookies','Política de privacidade','Este aviso guarda apenas a sua confirmação durante 180 dias. Não implica consentimento para rastreamento.','Idioma: 365 dias; sessão: 8 horas por defeito; associação do dispositivo (Pro): 400 dias; proteção CSRF: necessária.'],
    tr:['Çerezler ve gizlilik','Güvenlik, oturum açma ve tercihler için gerekli çerezleri kullanıyoruz. İsteğe bağlı analiz ve pazarlama çerezleri etkin değildir.','Anladım','Çerez ayrıntıları','Gizlilik bildirimi','Bu bildirim yalnızca onayınızı 180 gün saklar. Takip için izin vermez.','Dil: 365 gün; oturum: varsayılan 8 saat; cihaz eşleştirme (Pro): 400 gün; CSRF koruması: gerekli.'],
    ru:['Файлы cookie и конфиденциальность','Мы используем необходимые cookie для безопасности, входа и настроек. Необязательные аналитические и рекламные cookie не активированы.','Понятно','Сведения о cookie','Политика конфиденциальности','Сохраняется только подтверждение ознакомления на 180 дней. Это не согласие на отслеживание.','Язык: 365 дней; сеанс: по умолчанию 8 часов; привязка устройства (Pro): 400 дней; защита CSRF: необходима.'],
    pl:['Pliki cookie i prywatność','Używamy niezbędnych plików cookie do zapewnienia bezpieczeństwa, logowania i zapamiętywania ustawień. Opcjonalne pliki analityczne i marketingowe nie są aktywne.','Rozumiem','Szczegóły plików cookie','Polityka prywatności','Zapisujemy wyłącznie potwierdzenie zapoznania się przez 180 dni. Nie jest to zgoda na śledzenie.','Język: 365 dni; sesja: domyślnie 8 godzin; powiązanie urządzenia (Pro): 400 dni; ochrona CSRF: niezbędna.'],
    fr:['Cookies et confidentialité','Nous utilisons des cookies nécessaires à la sécurité, à la connexion et aux préférences. Les cookies facultatifs d’analyse et de marketing ne sont pas activés.','Compris','Détails des cookies','Politique de confidentialité','Cet avis conserve uniquement votre confirmation pendant 180 jours. Il ne constitue pas un consentement au suivi.','Langue : 365 jours ; session : 8 heures par défaut ; association de l’appareil (Pro) : 400 jours ; protection CSRF : nécessaire.'],
    it:['Cookie e privacy','Utilizziamo cookie necessari per sicurezza, accesso e preferenze. I cookie facoltativi di analisi e marketing non sono attivi.','Ho capito','Dettagli sui cookie','Informativa sulla privacy','Questo avviso memorizza solo la conferma di lettura per 180 giorni. Non costituisce consenso al tracciamento.','Lingua: 365 giorni; sessione: 8 ore per impostazione predefinita; associazione dispositivo (Pro): 400 giorni; protezione CSRF: necessaria.'],
    nl:['Cookies en privacy','Wij gebruiken noodzakelijke cookies voor beveiliging, aanmelding en voorkeuren. Optionele analyse- en marketingcookies zijn niet actief.','Begrepen','Cookiegegevens','Privacyverklaring','Deze melding bewaart alleen uw bevestiging gedurende 180 dagen. Dit is geen toestemming voor tracking.','Taal: 365 dagen; sessie: standaard 8 uur; apparaatkoppeling (Pro): 400 dagen; CSRF-bescherming: noodzakelijk.']
  };
  function acknowledged() {
    try { return document.cookie.split(';').some(part => part.trim() === KEY + '=ack'); }
    catch (_) { return false; }
  }
  function remember() {
    try { document.cookie = KEY + '=ack; Max-Age=' + MAX_AGE + '; Path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : ''); } catch (_) {}
  }
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }
  function init() {
    if (document.getElementById('pf-cookie-notice')) return;
    const panel = el('section','pf-cookie-notice');
    panel.id = 'pf-cookie-notice';
    panel.setAttribute('aria-labelledby','pf-cookie-title');
    panel.setAttribute('role','region');
    panel.hidden = acknowledged();
    const title = el('h2','pf-cookie-title'); title.id = 'pf-cookie-title';
    const intro = el('p','pf-cookie-copy');
    const details = el('details','pf-cookie-details');
    const summary = el('summary','');
    const inventory = el('p','');
    const explanation = el('p','pf-cookie-explanation');
    const privacy = el('a','pf-cookie-privacy'); privacy.href = '/legal/privacy/';
    details.append(summary,inventory,privacy);
    const close = el('button','pf-cookie-ack'); close.type = 'button';
    panel.append(title,intro,details,explanation,close);
    const trigger = el('button','pf-cookie-trigger'); trigger.type = 'button';
    trigger.setAttribute('aria-controls',panel.id);
    const footer = document.querySelector('.legal-links') || document.querySelector('.legal-footer-nav') || document.querySelector('#footer .footer-grid > div:last-child') || document.querySelector('.side-footer') || document.querySelector('#footer, footer, .legal-page') || document.body;
    footer.append(trigger);
    document.body.append(panel);
    function translate() {
      const language = (document.documentElement.lang || 'de').toLowerCase().split('-')[0];
      const t = COPY[language] || COPY.de;
      [title,intro,close,summary,privacy,explanation,inventory].forEach((node,i) => { if(node.textContent !== t[i]) node.textContent = t[i]; });
      if(trigger.textContent !== t[3]) trigger.textContent = t[3];
    }
    function sync() { trigger.setAttribute('aria-expanded',String(!panel.hidden)); }
    trigger.addEventListener('click',() => { panel.hidden = false; details.open = true; sync(); summary.focus(); });
    close.addEventListener('click',() => { remember(); panel.hidden = true; sync(); trigger.focus({preventScroll:true}); });
    panel.addEventListener('keydown',event => { if(event.key === 'Escape') { panel.hidden = true; sync(); trigger.focus({preventScroll:true}); } });
    translate(); sync();
    new MutationObserver(translate).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded',init,{once:true}); else init();
})();
