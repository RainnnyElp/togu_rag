(function () {
  const current = document.currentScript;
  const scriptUrl = new URL(current.src);
  const baseUrl = scriptUrl.origin;

  window.TOGU_CHAT_CONFIG = Object.assign(
    {
      apiBaseUrl: baseUrl + '/api',
      assetsBaseUrl: baseUrl,
      title: 'Помощник ТОГУ',
      subtitle: 'Онлайн · demo mode',
      accentColor: '#1d4ed8',
      welcomeMessage: 'Здравствуйте! Это встраиваемый виджет. Подключите реальный backend и оставьте этот UI как клиентский слой.',
      quickActions: ['Документы', 'Контакты', 'Общежитие', 'Telegram'],
      persistHistory: true
    },
    window.TOGU_CHAT_CONFIG || {}
  );

  const widgetScript = document.createElement('script');
  widgetScript.src = baseUrl + '/widget.js';
  widgetScript.defer = true;
  document.head.appendChild(widgetScript);
})();
