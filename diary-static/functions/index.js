/**
 * index.js — Cloud Functions エントリーポイント
 */
const { receiveGmail } = require("./receiveGmail");
const { receiveLine } = require("./receiveLine");

exports.receiveGmail = receiveGmail;
exports.receiveLine = receiveLine;
