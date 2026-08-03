'use strict';

/**
 * Log estruturado com redação de campos sensíveis.
 *
 * O `console.log` anterior imprimia o número completo do cartão junto com a
 * chave do gateway de pagamento. Aqui qualquer campo sensível passa por
 * `redact` antes de chegar ao stream.
 */

const LEVELS = { error: 0, warn: 1, info: 2, debug: 3 };
const SENSITIVE_KEYS = new Set([
  'card',
  'cartao',
  'pass',
  'pwd',
  'senha',
  'password',
  'token',
  'authorization',
  'paymentgatewaykey',
  'apikey',
]);

function redactValue(key, value) {
  if (!SENSITIVE_KEYS.has(String(key).toLowerCase())) return value;
  const text = String(value);
  // Cartões guardam os 4 últimos dígitos para conciliação; o resto some.
  if (/^\d{12,19}$/.test(text)) return `****${text.slice(-4)}`;
  return '[REDACTED]';
}

function redact(context = {}) {
  return Object.fromEntries(
    Object.entries(context).map(([key, value]) => [key, redactValue(key, value)]),
  );
}

class Logger {
  constructor(level = 'info', sink = console) {
    this._threshold = LEVELS[level] ?? LEVELS.info;
    this._sink = sink;
  }

  _emit(level, message, context) {
    if (LEVELS[level] > this._threshold) return;
    const line = { ts: new Date().toISOString(), level, message, ...redact(context) };
    this._sink.log(JSON.stringify(line));
  }

  error(message, context) {
    this._emit('error', message, context);
  }

  warn(message, context) {
    this._emit('warn', message, context);
  }

  info(message, context) {
    this._emit('info', message, context);
  }

  debug(message, context) {
    this._emit('debug', message, context);
  }
}

module.exports = { Logger, redact };
