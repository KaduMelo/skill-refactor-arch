'use strict';

/**
 * Carga inicial de desenvolvimento.
 *
 * A senha do usuário de exemplo é gravada com hash — antes ia direto como
 * texto puro (`'123'`) no INSERT.
 */

async function seed(database, passwordHasher) {
  const { count } = await database.get('SELECT COUNT(*) AS count FROM users');
  if (count > 0) return;

  await database.run('INSERT INTO users (name, email, pass) VALUES (?, ?, ?)', [
    'Leonan',
    'leonan@fullcycle.com.br',
    passwordHasher.hash('123'),
  ]);
  await database.run(
    'INSERT INTO courses (title, price, active) VALUES (?, ?, ?), (?, ?, ?)',
    ['Clean Architecture', 997.0, 1, 'Docker', 497.0, 1],
  );
  await database.run('INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)', [1, 1]);
  await database.run(
    'INSERT INTO payments (enrollment_id, amount, status) VALUES (?, ?, ?)',
    [1, 997.0, 'PAID'],
  );
}

module.exports = { seed };
