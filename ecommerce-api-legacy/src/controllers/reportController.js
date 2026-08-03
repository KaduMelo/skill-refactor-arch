'use strict';

/** Fronteira HTTP do relatório financeiro. */
class ReportController {
  constructor(service) {
    this._service = service;
  }

  async financial(_req, res) {
    res.status(200).json(await this._service.financialReport());
  }
}

module.exports = { ReportController };
