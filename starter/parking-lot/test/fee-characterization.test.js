const test = require('node:test');
const assert = require('node:assert');
const { calculateFee } = require('../src/fee');

test('xe máy gửi đúng 4 giờ ban ngày', () => {
  assert.strictEqual(calculateFee('motorbike', '07:30', '11:30'), 3000);
});

test('xe máy gửi hơn 4 giờ lẻ 40 phút làm tròn thành 5 giờ', () => {
  assert.strictEqual(calculateFee('motorbike', '07:30', '12:10'), 4000);
});

test('xe máy lấy xe đúng 22:00 bị cộng phụ thu gửi đêm', () => {
  assert.strictEqual(calculateFee('motorbike', '18:00', '22:00'), 8000);
});

test('xe máy gửi nhiều giờ ban ngày đến khuya chạm mức tối đa 15.000', () => {
  assert.strictEqual(calculateFee('motorbike', '06:00', '23:00'), 15000);
});

test('xe đạp gửi 6 giờ ban ngày', () => {
  assert.strictEqual(calculateFee('bicycle', '07:00', '13:00'), 3000);
});

test('xe đạp gửi dưới 4 giờ nhưng lấy xe sau 22:00', () => {
  assert.strictEqual(calculateFee('bicycle', '21:00', '23:30'), 5000);
});

test('chỗ lạ: xe máy gửi qua đêm (22:00 đến 05:00) tính thời gian âm nên chỉ lấy giá 4 giờ đầu + phụ thu đêm', () => {
  assert.strictEqual(calculateFee('motorbike', '22:00', '05:00'), 8000);
});
