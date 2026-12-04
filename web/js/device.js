// Detecção de celular/tablet. Tudo que é específico de celular depende SÓ disto,
// para o comportamento no computador continuar exatamente igual.
const ua = navigator.userAgent || "";
export const IS_MOBILE =
  new URLSearchParams(location.search).has("mobile") ||              // forçar em testes
  (navigator.userAgentData && navigator.userAgentData.mobile === true) ||
  /Android|iPhone|iPad|iPod|Mobile|Silk|Kindle/i.test(ua) ||
  (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);             // iPad com iPadOS 13+
