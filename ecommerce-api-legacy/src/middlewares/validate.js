'use strict';

/**
 * Validação declarativa de payload.
 *
 * A validação anterior era `if (!u || !e || !cid || !cc)` — só presença, sem
 * tipo. Um `card` numérico em vez de string fazia `cc.startsWith` lançar
 * TypeError dentro de um callback e, sem error handler, derrubava o processo.
 */

const { ValidationError } = require('../errors/AppError');

/** Mantém a mensagem 'Bad Request' do contrato legado. */
function validateBody(schema) {
  return function validateBodyMiddleware(req, _res, next) {
    try {
      req.validated = schema(req.body || {});
      next();
    } catch (err) {
      next(err);
    }
  };
}

/**
 * Corpo do checkout.
 *
 * As chaves do payload (`usr`, `eml`, `pwd`, `c_id`, `card`) são mantidas —
 * renomeá-las quebraria os clientes. O mapeamento para nomes de domínio
 * acontece aqui, uma única vez, na fronteira.
 */
function checkoutSchema(body) {
  const nome = body.usr;
  const email = body.eml;
  const senha = body.pwd;
  const cursoId = Number(body.c_id);
  const cartao = body.card === undefined || body.card === null ? '' : String(body.card);

  if (!nome || !email || !body.c_id || !cartao) {
    throw new ValidationError('Bad Request');
  }
  if (!Number.isInteger(cursoId) || cursoId <= 0) {
    throw new ValidationError('Bad Request');
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(email))) {
    throw new ValidationError('Bad Request');
  }
  if (!/^\d{13,19}$/.test(cartao)) {
    throw new ValidationError('Bad Request');
  }
  // Antes, um checkout sem senha criava a conta com o default '123456'.
  if (!senha || String(senha).length < 3) {
    throw new ValidationError('Bad Request');
  }

  return { nome: String(nome), email: String(email), senha: String(senha), cursoId, cartao };
}

function userIdParamSchema(params) {
  const id = Number(params.id);
  if (!Number.isInteger(id) || id <= 0) {
    throw new ValidationError('Id inválido');
  }
  return { id };
}

function validateParams(schema) {
  return function validateParamsMiddleware(req, _res, next) {
    try {
      req.validatedParams = schema(req.params || {});
      next();
    } catch (err) {
      next(err);
    }
  };
}

module.exports = { validateBody, validateParams, checkoutSchema, userIdParamSchema };
