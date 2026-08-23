import api from '../../../services/api';

export const categoryService = {
    list: async (params = {}) => (await api.get('/products/categories', { params })).data,
    get: async (id) => (await api.get(`/products/categories/${id}`)).data,
    create: async (payload) => (await api.post('/products/categories', payload)).data,
    update: async (id, payload) => (await api.put(`/products/categories/${id}`, payload)).data,
    remove: async (id) => (await api.delete(`/products/categories/${id}`)).data,
};
