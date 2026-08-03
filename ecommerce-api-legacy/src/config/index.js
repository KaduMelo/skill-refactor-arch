'use strict';

/**
 * Configuração lida do ambiente.
 *
 * O objeto `config` anterior trazia, literais no código, a senha do banco de
 * produção e uma chave `pk_live_` do gateway de pagamento. Nada disso mora mais
 * aqui: cada valor vem de `process.env`, com defaults seguros para
 * desenvolvimento e falha explícita em produção.
 */

const toBool = (value, fallback = false) =>
  value === undefined ? fallback : ['1', 'true', 'yes', 'on'].includes(String(value).toLowerCase());

const config = Object.freeze({
  env: process.env.NODE_ENV || 'development',
  port: Number(process.env.PORT || 3000),
  databaseUrl: process.env.DATABASE_URL || ':memory:',
  logLevel: process.env.LOG_LEVEL || 'info',
  authEnabled: toBool(process.env.AUTH_ENABLED, false),
  seedOnBoot: toBool(process.env.SEED_ON_BOOT, true),
  paymentGatewayKey: process.env.PAYMENT_GATEWAY_KEY || '',
  smtpUser: process.env.SMTP_USER || '',
  cacheMaxEntries: Number(process.env.CACHE_MAX_ENTRIES || 500),
});

function assertProductionConfig(cfg = config) {
  if (cfg.env !== 'production') return;

  const missing = ['PAYMENT_GATEWAY_KEY', 'DATABASE_URL'].filter((key) => !process.env[key]);
  if (missing.length > 0) {
    throw new Error(`variáveis obrigatórias ausentes em produção: ${missing.join(', ')}`);
  }
}

module.exports = { config, assertProductionConfig };
