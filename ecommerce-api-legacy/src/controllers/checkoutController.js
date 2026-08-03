'use strict';

/** Fronteira HTTP do checkout: recebe o payload já validado, delega, responde. */
class CheckoutController {
  constructor(service) {
    this._service = service;
  }

  async create(req, res) {
    const { enrollmentId } = await this._service.execute(req.validated);
    res.status(200).json({ msg: 'Sucesso', enrollment_id: enrollmentId });
  }
}

module.exports = { CheckoutController };
