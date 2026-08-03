'use strict';

/**
 * Erros de domínio.
 *
 * Os serviços lançam; os controllers não capturam; o middleware de erro traduz
 * para HTTP. Substitui os `res.status(...).send('Erro DB')` espalhados pelos
 * callbacks.
 */

class AppError extends Error {
  constructor(message, status = 500) {
    super(message);
    this.name = this.constructor.name;
    this.status = status;
    Error.captureStackTrace(this, this.constructor);
  }
}

class ValidationError extends AppError {
  constructor(message = 'Bad Request') {
    super(message, 400);
  }
}

class AuthenticationError extends AppError {
  constructor(message = 'Não autenticado') {
    super(message, 401);
  }
}

class AuthorizationError extends AppError {
  constructor(message = 'Acesso negado') {
    super(message, 403);
  }
}

class NotFoundError extends AppError {
  constructor(message = 'Recurso não encontrado') {
    super(message, 404);
  }
}

/**
 * Regra de negócio violada. Mantém 400 (e não 422) porque o endpoint legado de
 * checkout já respondia 400 para pagamento recusado — o contrato existente é a
 * restrição.
 */
class BusinessRuleError extends AppError {
  constructor(message = 'Operação não permitida') {
    super(message, 400);
  }
}

module.exports = {
  AppError,
  ValidationError,
  AuthenticationError,
  AuthorizationError,
  NotFoundError,
  BusinessRuleError,
};
