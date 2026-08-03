'use strict';

/**
 * Entry point.
 *
 * Separado da factory: `buildApp()` monta a aplicação e este arquivo apenas a
 * sobe. Assim os testes constroem o app sem abrir socket.
 */

const { buildApp } = require('./src/app');
const { config, assertProductionConfig } = require('./src/config');
const { Logger } = require('./src/infrastructure/logger');

const logger = new Logger(config.logLevel);

async function main() {
  assertProductionConfig(config);
  const app = await buildApp({ config, logger });
  app.listen(config.port, () => {
    logger.info('servidor iniciado', { port: config.port, env: config.env });
  });
}

main().catch((err) => {
  logger.error('falha ao iniciar a aplicação', { message: err.message, stack: err.stack });
  process.exit(1);
});
