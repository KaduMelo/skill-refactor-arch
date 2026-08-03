'use strict';

/**
 * Regras de usuário.
 *
 * A exclusão roda em transação com as FKs ligadas: matrículas e pagamentos do
 * usuário são removidos em cascata pelo próprio banco, em vez de ficarem
 * apontando para uma linha inexistente e corromperem o relatório financeiro.
 */

const { NotFoundError } = require('../errors/AppError');

class UserService {
  constructor({ database, users, auditLogs, logger }) {
    this._database = database;
    this._users = users;
    this._auditLogs = auditLogs;
    this._logger = logger;
  }

  async remove(userId) {
    return this._database.transaction(async (tx) => {
      const user = await this._users.findById(userId, tx);
      if (!user) throw new NotFoundError('Usuário não encontrado');

      await this._users.deleteById(userId, tx);
      await this._auditLogs.record(`Usuário ${userId} removido`, tx);

      this._logger.info('usuário removido', { userId });
      return user;
    });
  }
}

module.exports = { UserService };
