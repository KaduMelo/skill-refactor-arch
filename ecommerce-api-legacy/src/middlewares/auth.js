'use strict';

/**
 * Autenticação e autorização.
 *
 * O projeto legado não tinha login nem token, então exigir credenciais
 * quebraria todos os clientes. O middleware está implementado e aplicado às
 * rotas privilegiadas (`/admin/*` e a exclusão de usuários), mas só entra em
 * vigor com `AUTH_ENABLED=true`.
 *
 * Enquanto a flag estiver desligada, o finding de autenticação continua
 * **aberto** no relatório: a proteção existe, mas não está ativa.
 */

const crypto = require('crypto');

const { AuthenticationError, AuthorizationError } = require('../errors/AppError');

function verifyToken(token, secret) {
  const [payload, signature] = String(token).split('.');
  if (!payload || !signature) return null;

  const expected = crypto.createHmac('sha256', secret).update(payload).digest('hex');
  const a = Buffer.from(signature);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;

  try {
    return JSON.parse(Buffer.from(payload, 'base64url').toString());
  } catch {
    return null;
  }
}

function buildAuthMiddlewares({ enabled, secret }) {
  const requireAuth = (req, _res, next) => {
    if (!enabled) return next();

    const header = req.headers.authorization || '';
    if (!header.startsWith('Bearer ')) return next(new AuthenticationError('Token ausente'));

    const claims = verifyToken(header.slice('Bearer '.length), secret);
    if (!claims) return next(new AuthenticationError('Token inválido'));

    req.user = claims;
    return next();
  };

  const requireRole = (...roles) => (req, _res, next) => {
    if (!enabled) return next();
    if (!roles.includes(req.user?.role)) return next(new AuthorizationError());
    return next();
  };

  return { requireAuth, requireRole };
}

module.exports = { buildAuthMiddlewares, verifyToken };
