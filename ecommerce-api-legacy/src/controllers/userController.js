'use strict';

/** Fronteira HTTP de usuários. */
class UserController {
  constructor(service) {
    this._service = service;
  }

  async remove(req, res) {
    await this._service.remove(req.validatedParams.id);
    // A mensagem legada dizia que "as matrículas e pagamentos ficaram sujos no
    // banco". Com o ON DELETE CASCADE do schema isso deixou de ser verdade, e
    // manter o texto anterior seria documentar um defeito que já não existe.
    res.status(200).send('Usuário deletado, junto com suas matrículas e pagamentos.');
  }
}

module.exports = { UserController };
