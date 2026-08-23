import React, { useState, useEffect } from 'react';
import LowStockWidget from '../widgets/LowStockWidget';
import NegativeStockWidget from '../widgets/NegativeStockWidget';
import { dashboardService } from '../services/dashboardService';
import { Clock, AlertTriangle } from 'lucide-react';
import { useLanguage } from '../../../i18n/LanguageContext';

const ExpiringBatchesWidget = () => {
    const { t } = useLanguage();
    const [batches, setBatches] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const fetch = async () => {
            try {
                const data = await dashboardService.getExpiringSoonBatches(14);
                setBatches(data);
            } catch (err) {
                console.error(err);
            } finally {
                setLoading(false);
            }
        };
        fetch();
    }, []);

    return (
        <div className="glass-panel p-6 bg-amber-50/50 border-amber-100 h-full overflow-hidden flex flex-col">
            <div className="flex items-center gap-2 mb-4 shrink-0">
                <div className="bg-amber-100 p-2 rounded-lg text-amber-600">
                    <Clock size={20} />
                </div>
                <h3 className="text-lg font-bold text-gray-800">{t('Expiring Soon')}</h3>
            </div>
            <div className="space-y-3 overflow-y-auto flex-1 pr-1">
                {loading ? (
                    <div className="space-y-3">
                        {[1, 2].map(i => (
                            <div key={i} className="h-16 bg-white/50 animate-pulse rounded-lg"></div>
                        ))}
                    </div>
                ) : batches.length === 0 ? (
                    <div className="text-center py-8 text-secondary text-sm">{t('No expiring batches.')}</div>
                ) : (
                    batches.map(b => (
                        <div key={b.batch_id} className="bg-white p-3 rounded-lg border border-amber-100 shadow-sm flex justify-between items-center">
                            <div>
                                <p className="font-medium text-gray-800 text-sm">{b.product_name}</p>
                                <p className="text-xs text-gray-500">
                                    {b.is_expired
                                        ? <span className="text-red-600 font-bold">{t('EXPIRED')}</span>
                                        : `${b.days_until_expiry} ${t('days left')}`
                                    }
                                </p>
                            </div>
                            <div className={`text-sm font-bold px-3 py-1 rounded-full ${b.is_expired ? 'bg-red-100 text-red-600' : 'bg-amber-100 text-amber-600'}`}>
                                {b.quantity} {t('units')}
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

const InventoryHealthView = () => {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" style={{ minHeight: '400px' }}>
            <LowStockWidget />
            <NegativeStockWidget />
            <ExpiringBatchesWidget />
        </div>
    );
};

export default InventoryHealthView;
