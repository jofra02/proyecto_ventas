import api from '../../../services/api';

export const catalogService = {
    list: async (params = {}) => (await api.get('/products/', { params })).data,
    get: async (id) => (await api.get(`/products/${id}`)).data,
    create: async (payload) => (await api.post('/products/', payload)).data,
    update: async (id, payload) => (await api.put(`/products/${id}`, payload)).data,
    remove: async (id) => (await api.delete(`/products/${id}`)).data,
    addBarcode: async (productId, barcode) =>
        (await api.post(`/products/${productId}/barcodes`, { barcode })).data,
    uploadImage: async (productId, file) => {
        const fd = new FormData();
        fd.append('file', file);
        return (await api.post(`/products/${productId}/image`, fd, {
            headers: { 'Content-Type': 'multipart/form-data' },
        })).data;
    },
    deleteImage: async (productId) =>
        (await api.delete(`/products/${productId}/image`)).data,
};
