'use strict';

/**
 * Composition root.
 *
 * Substitui a classe `AppManager`, que abria o banco no construtor, criava o
 * schema, semeava dados, registrava rotas e implementava as regras de checkout
 * e relatório. Aqui a única responsabilidade é montar o grafo:
 * config → banco → repositórios → serviços → controllers → rotas → middlewares.
 *
 * `buildApp` recebe suas dependências, então um teste pode injetar outro banco
 * ou outro gateway de pagamento sem tocar em nenhum outro arquivo.
 */

const express = require('express');

const { config: defaultConfig } = require('./config');
const { Database } = require('./infrastructure/database');
const { Logger } = require('./infrastructure/logger');
const { migrate } = require('./infrastructure/migrations');
const { seed } = require('./infrastructure/seed');

const { UserRepository } = require('./models/userRepository');
const { CourseRepository } = require('./models/courseRepository');
const { EnrollmentRepository } = require('./models/enrollmentRepository');
const { PaymentRepository } = require('./models/paymentRepository');
const { AuditLogRepository } = require('./models/auditLogRepository');

const { PasswordHasher } = require('./services/passwordHasher');
const { FakePaymentGateway } = require('./services/paymentGateway');
const { CacheService } = require('./services/cacheService');
const { CheckoutService } = require('./services/checkoutService');
const { ReportService } = require('./services/reportService');
const { UserService } = require('./services/userService');

const { CheckoutController } = require('./controllers/checkoutController');
const { ReportController } = require('./controllers/reportController');
const { UserController } = require('./controllers/userController');

const { buildRoutes } = require('./routes');
const { buildAuthMiddlewares } = require('./middlewares/auth');
const { buildErrorHandler, notFoundHandler } = require('./middlewares/errorHandler');

async function buildApp({ config = defaultConfig, database, logger } = {}) {
  logger = logger || new Logger(config.logLevel);

  // Infraestrutura
  const db = database || (await Database.open(config.databaseUrl));
  await migrate(db);
  if (config.seedOnBoot) await seed(db, new PasswordHasher());

  // Repositórios
  const users = new UserRepository(db);
  const courses = new CourseRepository(db);
  const enrollments = new EnrollmentRepository(db);
  const payments = new PaymentRepository(db);
  const auditLogs = new AuditLogRepository(db);

  // Serviços
  const passwordHasher = new PasswordHasher();
  const paymentGateway = new FakePaymentGateway({ apiKey: config.paymentGatewayKey, logger });
  const cache = new CacheService({ maxEntries: config.cacheMaxEntries });

  const checkoutService = new CheckoutService({
    database: db,
    users,
    courses,
    enrollments,
    payments,
    auditLogs,
    paymentGateway,
    passwordHasher,
    cache,
    logger,
  });
  const reportService = new ReportService({ courses, enrollments });
  const userService = new UserService({ database: db, users, auditLogs, logger });

  // Controllers
  const checkout = new CheckoutController(checkoutService);
  const report = new ReportController(reportService);
  const user = new UserController(userService);

  // Aplicação
  const app = express();
  app.use(express.json());
  app.locals.database = db;

  const auth = buildAuthMiddlewares({
    enabled: config.authEnabled,
    secret: config.paymentGatewayKey || 'dev-only-insecure-secret',
  });
  app.use('/api', buildRoutes({ checkout, report, user, auth }));

  // Middlewares de erro — sempre por último.
  app.use(notFoundHandler);
  app.use(buildErrorHandler(logger));

  return app;
}

module.exports = { buildApp };
