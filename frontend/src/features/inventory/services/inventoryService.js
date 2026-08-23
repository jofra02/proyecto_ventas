import api from '../../../services/api';

export const inventoryService = {
    getStockLevels: async () => (await api.get('/inventory/stock')).data,
    getProductStockDetails: async (productId) =>
        (await api.get(`/inventory/stock/${productId}/details`)).data,
    receive: async (payload) => (await api.post('/inventory/receive', payload)).data,
    receiveBatch: async (payload) => (await api.post('/inventory/receive-batch', payload)).data,
    adjust: async (payload) => (await api.post('/inventory/adjust', payload)).data,
    getLowStockAlerts: async () => (await api.get('/inventory/alerts/low-stock')).data,
    getNegativeStockAlerts: async () => (await api.get('/inventory/alerts/negative-stock')).data,
    getExpiringSoon: async (days = 7) =>
        (await api.get('/inventory/expiring-soon', { params: { days } })).data,
};
