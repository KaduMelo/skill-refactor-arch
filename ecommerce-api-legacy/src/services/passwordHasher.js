'use strict';

/**
 * Hash de senha com scrypt (built-in do Node — nenhuma dependência nova).
 *
 * Substitui `badCrypto`, que concatenava 10.000 vezes os dois primeiros
 * caracteres do base64 da senha: uma função sem salt, reversível, e cujo
 * resultado dependia apenas dos ~2 primeiros caracteres da entrada — ou seja,
 * qualquer senha com o mesmo prefixo produzia o mesmo "hash".
 */

const crypto = require('crypto');

const KEY_LENGTH = 64;
const SALT_BYTES = 16;

class PasswordHasher {
  hash(plain) {
    const salt = crypto.randomBytes(SALT_BYTES).toString('hex');
    const derived = crypto.scryptSync(plain, salt, KEY_LENGTH).toString('hex');
    return `scrypt$${salt}$${derived}`;
  }

  verify(plain, stored) {
    const [scheme, salt, expected] = String(stored).split('$');
    if (scheme !== 'scrypt' || !salt || !expected) return false;

    const derived = crypto.scryptSync(plain, salt, KEY_LENGTH).toString('hex');
    // Comparação em tempo constante: um `===` vaza informação por timing.
    return crypto.timingSafeEqual(Buffer.from(derived, 'hex'), Buffer.from(expected, 'hex'));
  }
}

module.exports = { PasswordHasher };
