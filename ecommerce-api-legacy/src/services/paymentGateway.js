'use strict';

/**
 * Integração de pagamento.
 *
 * A "integração" original era `cc.startsWith("4") ? "PAID" : "DENIED"` escrito
 * dentro do handler HTTP, precedido de um `console.log` com o número do cartão
 * e a chave de produção. A regra continua a mesma — trocá-la seria mudança de
 * comportamento, não refatoração — mas agora está isolada atrás de uma
 * interface: substituir por um PSP real é implementar `charge` em outra classe
 * e trocar uma linha no composition root.
 */

const PAYMENT_STATUS = Object.freeze({ PAID: 'PAID', DENIED: 'DENIED' });

class FakePaymentGateway {
  constructor({ apiKey = '', logger }) {
    this._apiKey = apiKey;
    this._logger = logger;
  }

  /** @returns {{status: string}} */
  charge({ card, amount, reference }) {
    // `card` é redigido pelo logger — nunca sai um PAN inteiro daqui.
    this._logger.info('cobrança processada', {
      card,
      amount,
      reference,
      gateway: this._apiKey ? 'configured' : 'sandbox',
    });

    const approved = String(card).startsWith('4');
    return { status: approved ? PAYMENT_STATUS.PAID : PAYMENT_STATUS.DENIED };
  }
}

module.exports = { FakePaymentGateway, PAYMENT_STATUS };
