'use strict';

/**
 * Tratamento de erro centralizado.
 *
 * Substitui os `res.status(500).send('Erro DB')` espalhados pelos callbacks —
 * e, principalmente, os callbacks que recebiam `err` e o ignoravam, devolvendo
 * 200 mesmo em falha.
 *
 * Precisa ser registrado por último e ter os quatro parâmetros: o Express
 * identifica um error handler pela aridade da função.
 */

const { AppError } = require('../errors/AppError');

function notFoundHandler(req, res) {
  res.status(404).json({ error: 'Rota não encontrada' });
}

function buildErrorHandler(logger) {
  return function errorHandler(err, req, res, _next) {
    if (err instanceof AppError) {
      logger.warn('erro de domínio', {
        message: err.message,
        status: err.status,
        path: req.path,
      });
      return res.status(err.status).json({ error: err.message });
    }

    logger.error('erro não tratado', { message: err.message, stack: err.stack, path: req.path });
    return res.status(500).json({ error: 'Erro interno do servidor' });
  };
}

module.exports = { buildErrorHandler, notFoundHandler };
