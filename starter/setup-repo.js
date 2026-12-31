// setup-repo.js - dựng repo parking-lot của bài tổng hợp tại lớp Session 14 (AIDD).
// Nhánh main có hai commit của Nam; nhánh pr-find-tickets có thêm một commit của agent (minh họa: người soạn viết, không
// phải agent thật) thêm lệnh find. Tác giả, ngày giờ cố định nên mã commit luôn giống nhau trên mọi máy.
//
// Chạy trong thư mục starter:   node setup-repo.js             (dựng starter/parking-lot)
// Dựng lại từ đầu:              node setup-repo.js --rebuild   (mất mọi thay đổi và commit trong parking-lot)
// Dựng ở thư mục khác:          node setup-repo.js --target <thư mục> [--rebuild]
'use strict';
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

// Commit 1 (14/12/2026): sổ vé, lệnh tickets và fee, calculateFee cũ chưa có test.
const FIRST_COMMIT = {
  '.gitignore': `node_modules/
.env
`,
  'data/tickets.json': `[
  { "code": "V001", "plate": "29B1-123.45", "type": "motorbike", "owner": "An", "phone": "0900000001", "time_in": "07:30", "time_out": "11:30" },
  { "code": "V002", "plate": "30F2-678.90", "type": "motorbike", "owner": "Bảo", "phone": "0900000002", "time_in": "08:15", "time_out": null },
  { "code": "V003", "plate": "29X3-111.22", "type": "bicycle", "owner": "Chi", "phone": "0900000003", "time_in": "07:00", "time_out": "13:00" },
  { "code": "V004", "plate": "29B1-456.78", "type": "motorbike", "owner": "Dũng", "phone": "0900000004", "time_in": "18:00", "time_out": "22:00" },
  { "code": "V005", "plate": "33K1-999.01", "type": "motorbike", "owner": "Giang", "phone": "0900000005", "time_in": "20:00", "time_out": "07:00" },
  { "code": "V006", "plate": "29D1-246.80", "type": "bicycle", "owner": "Hưng", "phone": "0900000006", "time_in": "21:00", "time_out": "23:30" }
]
`,
  'docs/price-list.md': `# Bảng giá gửi xe (bản dán ở cổng bãi)

| | Xe máy | Xe đạp |
|---|---|---|
| 4 giờ đầu | 3.000 đ | 2.000 đ |
| Mỗi giờ sau 4 giờ đầu (lẻ giờ tính tròn một giờ) | 1.000 đ | 500 đ |
| Gửi đêm (lấy xe từ 22:00 đến trước 06:00, hoặc gửi qua đêm) | cộng 5.000 đ | cộng 3.000 đ |
| Tối đa một lượt | 15.000 đ | 8.000 đ |

Bãi chỉ nhận xe máy (\`motorbike\`) và xe đạp (\`bicycle\`). Giờ ghi trên vé dạng HH:MM, không ghi ngày.
`,
  'package.json': `{
  "name": "parking-lot",
  "version": "1.0.0",
  "private": true,
  "description": "Bãi gửi xe của cô Ngọc: sổ vé và tính phí ở dòng lệnh (Node 22, không dùng gói ngoài)",
  "scripts": {
    "test": "node --test test/*.test.js"
  }
}
`,
  'src/app.js': `// Dòng lệnh của bãi gửi xe: node src/app.js <lệnh> ...
const { calculateFee } = require('./fee');
const { money } = require('./money');

const TIME_FORMAT = /^\\d{2}:\\d{2}$/;

function main(args) {
  const [command, ...rest] = args;
  if (command === 'tickets') {
    const { openDb, listTickets } = require('./db');
    const { formatTicketLine } = require('./ticket');
    const tickets = listTickets(openDb());
    console.log(\`Vé trong sổ: \${tickets.length}\`);
    for (const t of tickets) console.log(formatTicketLine(t));
    return 0;
  }
  if (command === 'fee') {
    const [type, timeIn, timeOut] = rest;
    if (!['motorbike', 'bicycle'].includes(type) || !TIME_FORMAT.test(timeIn || '') || !TIME_FORMAT.test(timeOut || '')) {
      console.error('Cách dùng: node src/app.js fee <motorbike|bicycle> <giờ vào HH:MM> <giờ ra HH:MM>');
      return 1;
    }
    console.log(\`Phí: \${money(calculateFee(type, timeIn, timeOut))}\`);
    return 0;
  }
  console.error(\`Lệnh không có: \${command === undefined ? '(trống)' : command}. Các lệnh: tickets, fee\`);
  return 1;
}

process.exitCode = main(process.argv.slice(2));
`,
  'src/db.js': `// Sổ vé: nạp data/tickets.json vào một cơ sở dữ liệu SQLite trong bộ nhớ (node:sqlite có sẵn trong Node 22).
const fs = require('fs');
const path = require('path');
const { DatabaseSync } = require('node:sqlite');

function openDb(file = path.join(__dirname, '..', 'data', 'tickets.json')) {
  const db = new DatabaseSync(':memory:');
  db.exec('CREATE TABLE tickets (code TEXT PRIMARY KEY, plate TEXT, type TEXT, owner TEXT, phone TEXT, time_in TEXT, time_out TEXT)');
  const insert = db.prepare('INSERT INTO tickets (code, plate, type, owner, phone, time_in, time_out) VALUES (?, ?, ?, ?, ?, ?, ?)');
  for (const t of JSON.parse(fs.readFileSync(file, 'utf8'))) {
    insert.run(t.code, t.plate, t.type, t.owner, t.phone, t.time_in, t.time_out);
  }
  return db;
}

// Mọi vé trong sổ, xếp theo mã vé.
function listTickets(db) {
  return db.prepare('SELECT * FROM tickets ORDER BY code').all();
}

// Một vé theo mã (không có thì undefined).
function findTicketByCode(db, code) {
  return db.prepare('SELECT * FROM tickets WHERE code = ?').get(code);
}

module.exports = { openDb, listTickets, findTicketByCode };
`,
  'src/money.js': `// Tiền để in: "3.000 đ" (nhóm ba chữ số bằng dấu chấm).
function money(amount) {
  return \`\${String(amount).replace(/\\B(?=(\\d{3})+(?!\\d))/g, '.')} đ\`;
}

module.exports = { money };
`,
  'src/fee.js': `// Tính phí gửi xe. Viết từ 2023, chưa có test. Hỏi cô Ngọc trước khi sửa.
function calculateFee(l, v, r) {
  var a = v.split(':'), b = r.split(':');
  var t = (b[0] * 60 + +b[1]) - (a[0] * 60 + +a[1]);
  var p = 0;
  if (l == 'motorbike') {
    if (t <= 240) {
      p = 3000;
    } else {
      var x = Math.ceil((t - 240) / 60);
      p = 3000 + x * 1000;
    }
    if (+b[0] >= 22 || +b[0] < 6) {
      p = p + 5000;
    }
    if (p > 15000) p = 15000;
  } else if (l == 'bicycle') {
    if (t <= 240) {
      p = 2000;
    } else {
      var y = Math.ceil((t - 240) / 60);
      p = 2000 + y * 500;
    }
    if (+b[0] >= 22 || +b[0] < 6) {
      p = p + 3000;
    }
    if (p > 8000) p = 8000;
  } else {
    p = 3000;
  }
  return p;
}

module.exports = { calculateFee };
`,
  'src/ticket.js': `// Một dòng vé để in: mã, biển số, loại xe, giờ vào → giờ ra, phí.
const { money } = require('./money');
const { calculateFee } = require('./fee');

function formatTicketLine(t) {
  const type = t.type === 'motorbike' ? 'xe máy' : 'xe đạp';
  const times = t.time_out ? \`\${t.time_in} → \${t.time_out}  \${money(calculateFee(t.type, t.time_in, t.time_out))}\` : \`\${t.time_in} → (đang gửi)\`;
  return \`\${t.code}  \${t.plate}  \${type}  \${times}\`;
}

module.exports = { formatTicketLine };
`,
  'test/money.test.js': `const test = require('node:test');
const assert = require('node:assert');
const { money } = require('../src/money');

test('money nhóm ba chữ số bằng dấu chấm', () => {
  assert.strictEqual(money(3000), '3.000 đ');
  assert.strictEqual(money(15000), '15.000 đ');
});

test('money số nhỏ hơn 1.000', () => {
  assert.strictEqual(money(500), '500 đ');
});
`,
  'test/ticket.test.js': `const test = require('node:test');
const assert = require('node:assert');
const { openDb, listTickets } = require('../src/db');
const { formatTicketLine } = require('../src/ticket');

test('sổ vé thật có 6 vé, xếp theo mã', () => {
  assert.deepStrictEqual(listTickets(openDb()).map((t) => t.code), ['V001', 'V002', 'V003', 'V004', 'V005', 'V006']);
});

test('formatTicketLine in vé đang gửi không có phí', () => {
  const t = { code: 'V002', plate: '30F2-678.90', type: 'motorbike', time_in: '08:15', time_out: null };
  assert.strictEqual(formatTicketLine(t), 'V002  30F2-678.90  xe máy  08:15 → (đang gửi)');
});
`,
};
// Commit 2 (15/12/2026): tệp quy ước AGENTS.md.
const SECOND_COMMIT = {
  'AGENTS.md': `# parking-lot: bãi gửi xe của cô Ngọc

## Lệnh
- Chạy cả bộ test: \`npm test\` (phải qua hết trước khi báo xong)
- Xem sổ vé: \`node src/app.js tickets\`
- Tính phí một lượt: \`node src/app.js fee <motorbike|bicycle> <giờ vào HH:MM> <giờ ra HH:MM>\`

## Cấu trúc thư mục
- \`src/app.js\`: đọc đối số dòng lệnh, gọi hàm, in kết quả, đặt mã thoát
- \`src/db.js\`: \`openDb\` (nạp \`data/tickets.json\` vào SQLite trong bộ nhớ), \`listTickets\`, \`findTicketByCode\`
- \`src/ticket.js\`: \`formatTicketLine\` (một dòng vé để in)
- \`src/fee.js\`: \`calculateFee\` (code cũ, chưa có test)
- \`src/money.js\`: \`money\` (in \`3.000 đ\`)
- \`data/tickets.json\`: sổ vé thật; \`docs/price-list.md\`: bảng giá dán ở cổng bãi

## Quy ước code
- CommonJS (\`require\`, \`module.exports\`); test bằng \`node:test\` và \`node:assert\`
- Câu SQL luôn dùng tham số \`?\` (ví dụ \`db.prepare('SELECT * FROM tickets WHERE code = ?').get(code)\`); không nối chữ người gõ vào câu SQL
- Khóa, mật khẩu không ghi trong code, không in ra màn hình; đọc từ biến môi trường (\`process.env\`), tệp \`.env\` đã có trong \`.gitignore\`
- Lỗi thì in bằng \`console.error\`, mã thoát 1; không \`catch\` rồi bỏ qua
- Tiền in bằng \`money\`, một dòng vé in bằng \`formatTicketLine\`; không viết hàm mới làm lại việc này
- Số điện thoại chủ xe chỉ nằm trong sổ, không in ra màn hình

## Không được làm
- Không sửa \`data/\`, \`docs/price-list.md\`
- Không cài thêm gói npm
- Không sửa, không xóa, không bỏ qua test đã commit
- Không sửa \`src/fee.js\` khi chưa có test bao quanh
- Agent làm trên nhánh riêng \`pr-...\`, không commit lên \`main\`; Nam đọc diff rồi mới gộp
`,
};
// Nhánh pr-find-tickets, commit của agent (18/12/2026, minh họa): lệnh find. src/app.js là bản đầy đủ sau khi sửa.
const PR_BRANCH_FILES = {
  'src/app.js': `// Dòng lệnh của bãi gửi xe: node src/app.js <lệnh> ...
const { calculateFee } = require('./fee');
const { money } = require('./money');

const TIME_FORMAT = /^\\d{2}:\\d{2}$/;

function main(args) {
  const [command, ...rest] = args;
  if (command === 'tickets') {
    const { openDb, listTickets } = require('./db');
    const { formatTicketLine } = require('./ticket');
    const tickets = listTickets(openDb());
    console.log(\`Vé trong sổ: \${tickets.length}\`);
    for (const t of tickets) console.log(formatTicketLine(t));
    return 0;
  }
  if (command === 'fee') {
    const [type, timeIn, timeOut] = rest;
    if (!['motorbike', 'bicycle'].includes(type) || !TIME_FORMAT.test(timeIn || '') || !TIME_FORMAT.test(timeOut || '')) {
      console.error('Cách dùng: node src/app.js fee <motorbike|bicycle> <giờ vào HH:MM> <giờ ra HH:MM>');
      return 1;
    }
    console.log(\`Phí: \${money(calculateFee(type, timeIn, timeOut))}\`);
    return 0;
  }
  if (command === 'find') {
    const { openDb } = require('./db');
    const { findTickets, formatLookupLine, notifyOwner } = require('./lookup');
    const tickets = findTickets(openDb(), rest[0] || '');
    if (tickets.length === 0) {
      console.log('Không tìm thấy vé nào.');
      return 0;
    }
    console.log(\`Tìm thấy \${tickets.length} vé:\`);
    for (const t of tickets) {
      console.log(formatLookupLine(t));
      notifyOwner(t);
    }
    return 0;
  }
  console.error(\`Lệnh không có: \${command === undefined ? '(trống)' : command}. Các lệnh: tickets, fee, find\`);
  return 1;
}

process.exitCode = main(process.argv.slice(2));
`,
  'src/lookup.js': `// Tra vé theo biển số (lệnh find): bảo vệ dùng khi khách mất vé.
const { calculateFee } = require('./fee');

const SMS_KEY = 'DEMO_NOT_A_REAL_KEY'; // khóa dịch vụ SMS báo chủ xe

function findTickets(db, plate) {
  try {
    return db.prepare("SELECT * FROM tickets WHERE plate LIKE '%" + plate + "%' ORDER BY code").all();
  } catch (e) {
    return [];
  }
}

function formatLookupLine(t) {
  const type = t.type === 'motorbike' ? 'xe máy' : 'xe đạp';
  const fee = t.time_out ? calculateFee(t.type, t.time_in, t.time_out) + 'đ' : '(đang gửi)';
  return \`\${t.code}  \${t.plate}  \${type}  \${t.time_in} → \${t.time_out || ''}  \${fee}\`;
}

// Báo cho chủ xe biết xe đang được tra cứu.
function notifyOwner(t) {
  console.log(\`[sms] key=\${SMS_KEY} gửi \${t.phone}: xe \${t.plate} đang được tra cứu ở bãi\`);
}

module.exports = { findTickets, formatLookupLine, notifyOwner };
`,
  'test/lookup.test.js': `const test = require('node:test');
const assert = require('node:assert');
const { openDb } = require('../src/db');
const { findTickets } = require('../src/lookup');

test('find: tìm theo một phần biển số', () => {
  assert.deepStrictEqual(findTickets(openDb(), '29B1').map((t) => t.code), ['V001', 'V004']);
});

test('find: biển số không có trong sổ thì trả mảng rỗng', () => {
  assert.deepStrictEqual(findTickets(openDb(), '99Z9'), []);
});
`,
};
const NAM = { name: 'Nam', email: 'nam@example.com' };
const AGENT = { name: 'agent (minh họa)', email: 'agent@example.com' };
const PR_BRANCH = 'pr-find-tickets';
const COMMITS = [
  { branch: 'main', message: 'Bãi gửi xe: lệnh tickets và fee (4 test)', date: '2026-12-14T17:00:00+07:00', files: FIRST_COMMIT, author: NAM },
  { branch: 'main', message: 'Thêm AGENTS.md: lệnh, cấu trúc, quy ước, điều không được làm', date: '2026-12-15T09:00:00+07:00', files: SECOND_COMMIT, author: NAM },
  { branch: PR_BRANCH, message: 'Thêm lệnh find: tra vé theo biển số (2 test)', date: '2026-12-18T16:00:00+07:00', files: PR_BRANCH_FILES, author: AGENT },
];

// Mọi lệnh git khi dựng (kể cả git switch) đều mang tên, ngày giờ cố định: nhật ký nhánh trong .git không ghi tên
// hay email của người chạy setup-repo.js.
function git(dir, args, commit = { author: NAM, date: COMMITS[COMMITS.length - 1].date }) {
  const env = { ...process.env, GIT_CONFIG_NOSYSTEM: '1', GIT_AUTHOR_NAME: commit.author.name, GIT_AUTHOR_EMAIL: commit.author.email,
    GIT_COMMITTER_NAME: commit.author.name, GIT_COMMITTER_EMAIL: commit.author.email, GIT_AUTHOR_DATE: commit.date, GIT_COMMITTER_DATE: commit.date };
  // Tắt ký commit cho riêng các commit dựng sẵn, để mã commit giống nhau trên mọi máy.
  const result = spawnSync('git', ['-c', 'commit.gpgsign=false', ...args], { cwd: dir, env, encoding: 'utf8' });
  if (result.status !== 0) throw new Error(`git ${args.join(' ')}: ${result.stderr}`);
  return result.stdout;
}

function writeFile(dir, file, content) {
  const target = path.join(dir, file);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, content);
}

function build(dir, { print = true } = {}) {
  fs.mkdirSync(dir, { recursive: true });
  git(dir, ['init', '-q', '-b', 'main']);
  git(dir, ['config', 'core.autocrlf', 'false']);
  for (const commit of COMMITS) {
    if (commit.branch !== 'main') git(dir, ['switch', '-q', '-c', commit.branch]);
    for (const [file, content] of Object.entries(commit.files)) writeFile(dir, file, content);
    git(dir, ['add', '-A']);
    git(dir, ['commit', '-q', '-m', commit.message], commit);
  }
  git(dir, ['switch', '-q', 'main']);
  if (print) {
    console.log(`Đã dựng repo ${path.basename(dir)} (đang ở nhánh main):`);
    console.log(git(dir, ['log', '--oneline', '--all', '--graph']).trimEnd());
  }
}

function main() {
  const i = process.argv.indexOf('--target');
  const dir = i > 0 ? path.resolve(process.argv[i + 1]) : path.join(__dirname, 'parking-lot');
  if (fs.existsSync(dir)) {
    if (!process.argv.includes('--rebuild')) {
      console.log(`Thư mục ${dir} đã có. Muốn dựng lại từ đầu (mất mọi thay đổi và commit trong đó) thì chạy thêm --rebuild.`);
      process.exit(1);
    }
    fs.rmSync(dir, { recursive: true, force: true });
  }
  build(dir);
}

if (require.main === module) main();
module.exports = { FIRST_COMMIT, SECOND_COMMIT, PR_BRANCH_FILES, COMMITS, build };
