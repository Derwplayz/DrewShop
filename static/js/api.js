const API = {
  base: '',
  async fetch(path, opts = {}) {
    const res = await fetch(this.base + path, {
      ...opts,
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', ...opts.headers },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  },
  get(path) { return this.fetch(path); },
  post(path, body) { return this.fetch(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined }); },
  put(path, body) { return this.fetch(path, { method: 'PUT', body: body ? JSON.stringify(body) : undefined }); },
  delete(path) { return this.fetch(path, { method: 'DELETE' }); },
  auth: {
    async me() { return API.get('/api/auth/me'); },
    async login(email, password) { return API.post('/api/auth/login', { email, password }); },
    async register(email, password, username) { return API.post('/api/auth/register', { email, password, username }); },
    async logout() { return API.post('/api/auth/logout'); },
    async updateProfile(data) { return API.post('/api/auth/update-profile', data); },
    async uploadAvatar(file) {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch((typeof API !== 'undefined' ? API.base : '') + '/api/auth/upload-avatar', {
        method: 'POST',
        credentials: 'include',
        body: fd,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || res.statusText);
      return data;
    },
  },
  games: {
    list: (v) => API.get('/api/games' + (v ? '?visible=true' : '')),
    async create(data) {
      const fd = new FormData();
      for (const [k, v] of Object.entries(data || {})) if (v !== undefined && v !== null) fd.append(k, v instanceof File ? v : (v === true ? 'true' : v === false ? 'false' : v));
      const res = await fetch(API.base + '/api/games', { method: 'POST', credentials: 'include', body: fd });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.error || res.statusText);
      return d;
    },
    async update(id, data) {
      const fd = new FormData();
      for (const [k, v] of Object.entries(data || {})) if (v !== undefined && v !== null) fd.append(k, v instanceof File ? v : (v === true ? 'true' : v === false ? 'false' : v));
      const res = await fetch(API.base + '/api/games/' + id, { method: 'PUT', credentials: 'include', body: fd });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.error || res.statusText);
      return d;
    },
  },
  items: { list: (gameId) => API.get('/api/items' + (gameId ? '?game_id=' + gameId : '')) },
  orders: {
    list: () => API.get('/api/orders'),
    deliver: (id) => API.post('/api/orders/' + id + '/deliver'),
    cancel: (id) => API.post('/api/orders/' + id + '/cancel'),
    requestCancel: (id) => API.post('/api/orders/' + id + '/request-cancel'),
    withdrawCancel: (id) => API.post('/api/orders/' + id + '/withdraw-cancel'),
    approveCancel: (id) => API.post('/api/orders/' + id + '/approve-cancel'),
    rejectCancel: (id) => API.post('/api/orders/' + id + '/reject-cancel'),
    reopen: (id) => API.post('/api/orders/' + id + '/reopen'),
  },
  giftcodes: { list: () => API.get('/api/giftcodes'), create: (amount, count) => API.post('/api/giftcodes', { amount, count }), delete: (id) => API.delete('/api/giftcodes/' + id), redeem: (code) => API.post('/api/giftcodes/redeem', { code }) },
  plisio: {
    createInvoice: (itemIds) => API.post('/api/plisio/create-invoice', { item_ids: itemIds }),
    createAddFundsInvoice: (amount) => API.post('/api/plisio/create-add-funds-invoice', { amount }),
  },
  balance: {
    pay: (itemIds) => API.post('/api/balance/pay', { item_ids: itemIds }),
    addFunds: (amount) => API.post('/api/stripe/create-add-funds', {
      amount,
      success_url: (typeof location !== 'undefined' ? location.origin : '') + '/store.html',
    }),
  },
  messages: {
    list: (orderId) => API.get('/api/messages?order_id=' + orderId),
    send: (orderId, content) => API.post('/api/messages', { order_id: orderId, content }),
    async sendWithFiles(orderId, content, files) {
      const fd = new FormData();
      fd.append('order_id', orderId);
      fd.append('content', content || '');
      for (const f of files || []) fd.append('files', f);
      const res = await fetch((typeof API !== 'undefined' ? API.base : '') + '/api/messages', {
        method: 'POST',
        credentials: 'include',
        body: fd,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || res.statusText);
      return data;
    },
  },
  vouches: { list: () => API.get('/api/vouches') },
  leaderboard: (limit) => API.get('/api/leaderboard' + (limit ? '?limit=' + limit : '')),
  categories: {
    list: () => API.get('/api/categories'),
    create: (name, game) => API.post('/api/categories', { name, game }),
    delete: (id) => API.delete('/api/categories/' + id),
  },
  stats: () => API.get('/api/stats'),
  store: {
    getStatus: () => API.get('/api/store/status'),
    setOffline: (offline) => API.put('/api/store/status', { offline }),
  },
};
