import React, { useState, useEffect } from 'react';
import { dashboardService } from '../services/dashboardService';
import { AlertOctagon, ChevronRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../../../i18n/LanguageContext';

const NegativeStockWidget = () => {
    const { t } = useLanguage();
    const [items, setItems] = useState([]);
    const [loading, setLoading] = useState(true);
    const navigate = useNavigate();

    useEffect(() => {
        const fetchAlerts = async () => {
            try {
                const data = await dashboardService.getNegativeStockAlerts();
                setItems(data);
            } catch (err) {
                console.error("Failed to fetch negative stock alerts", err);
            } finally {
                setLoading(false);
            }
        };
        fetchAlerts();
    }, []);

    return (
        <div className="glass-panel p-6 bg-red-50/50 border-red-100 h-full overflow-hidden flex flex-col">
            <div className="flex justify-between items-center mb-4 shrink-0">
                <div className="flex items-center gap-2">
                    <div className="bg-red-100 p-2 rounded-lg text-red-600">
                        <AlertOctagon size={20} />
                    </div>
                    <h3 className="text-lg font-bold text-gray-800">{t('Negative Stock')}</h3>
                </div>
                <button
                    onClick={() => navigate('/inventory')}
                    className="text-sm text-red-600 font-medium hover:text-red-800 flex items-center"
                >
                    {t('View All')} <ChevronRight size={16} />
                </button>
            </div>

            <div className="space-y-3 overflow-y-auto flex-1 pr-1">
                {loading ? (
                    <div className="space-y-3">
                        {[1, 2].map(i => (
                            <div key={i} className="h-16 bg-white/50 animate-pulse rounded-lg"></div>
                        ))}
                    </div>
                ) : items.length === 0 ? (
                    <div className="text-center py-8 text-secondary text-sm">{t('No negative stock items.')}</div>
                ) : (
                    items.map(item => (
                        <div key={item.product_id} className="bg-white p-3 rounded-lg border border-red-100 shadow-sm flex justify-between items-center">
                            <div>
                                <p className="font-medium text-gray-800 text-sm truncate max-w-[120px]" title={item.name}>{item.name}</p>
                                <p className="text-xs text-gray-500">{item.sku}</p>
                            </div>
                            <div className="text-sm font-bold px-3 py-1 rounded-full bg-red-100 text-red-600">
                                {item.quantity}
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

export default NegativeStockWidget;
