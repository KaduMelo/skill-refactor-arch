'use strict';

/**
 * Tabela de rotas — apenas caminho → middleware → método de controller.
 * Nenhuma lógica, nenhum acesso a banco.
 */

const express = require('express');

const {
  validateBody,
  validateParams,
  checkoutSchema,
  userIdParamSchema,
} = require('../middlewares/validate');

/**
 * Encaminha rejeições de handlers assíncronos para o middleware de erro.
 * No Express 4 uma promise rejeitada em um handler não chega ao `errorHandler`
 * sozinha — sem este wrapper, a falha vira uma unhandled rejection.
 */
const asyncHandler = (handler) => (req, res, next) =>
  Promise.resolve(handler(req, res, next)).catch(next);

function buildRoutes({ checkout, report, user, auth }) {
  const router = express.Router();

  router.post(
    '/checkout',
    validateBody(checkoutSchema),
    asyncHandler(checkout.create.bind(checkout)),
  );

  router.get(
    '/admin/financial-report',
    auth.requireAuth,
    auth.requireRole('admin'),
    asyncHandler(report.financial.bind(report)),
  );

  router.delete(
    '/users/:id',
    auth.requireAuth,
    auth.requireRole('admin'),
    validateParams(userIdParamSchema),
    asyncHandler(user.remove.bind(user)),
  );

  return router;
}

module.exports = { buildRoutes, asyncHandler };
