'use strict';

/**
 * Cache em memória com limite de tamanho.
 *
 * Substitui o `globalCache` mutável do módulo `utils`, que crescia sem limite
 * (uma entrada por usuário que fizesse checkout, mantida para sempre) e era
 * compartilhado por todas as requisições e por todos os testes.
 */

class CacheService {
  constructor({ maxEntries = 500 } = {}) {
    this._maxEntries = maxEntries;
    this._entries = new Map();
  }

  set(key, value) {
    // Map preserva ordem de inserção: a chave mais antiga sai primeiro.
    if (this._entries.size >= this._maxEntries) {
      this._entries.delete(this._entries.keys().next().value);
    }
    this._entries.set(key, value);
  }

  get(key) {
    return this._entries.get(key);
  }

  get size() {
    return this._entries.size;
  }
}

module.exports = { CacheService };
