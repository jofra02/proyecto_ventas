import React from 'react';
import SalesTrendWidget from '../widgets/SalesTrendWidget';
import TopProductsWidget from '../widgets/TopProductsWidget';
import { useLanguage } from '../../../i18n/LanguageContext';

const SalesPerformanceView = ({ timeRange = 7 }) => {
    const { t } = useLanguage();

    return (
        <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2" style={{ minHeight: '400px' }}>
                    <SalesTrendWidget globalTimeRange={timeRange} />
                </div>
                <div style={{ minHeight: '400px' }}>
                    <TopProductsWidget />
                </div>
            </div>
        </div>
    );
};

export default SalesPerformanceView;
