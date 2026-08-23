import React, { useState } from 'react';
import DashboardLayout from './components/DashboardLayout';
import OverviewView from './views/OverviewView';
import SalesPerformanceView from './views/SalesPerformanceView';
import InventoryHealthView from './views/InventoryHealthView';
import CustomView from './views/CustomView';
import ErrorBoundary from '../../components/common/ErrorBoundary';

const Dashboard = () => {
    const [currentView, setCurrentView] = useState('overview');
    const [timeRange, setTimeRange] = useState(7);
    const renderView = () => {
        switch (currentView) {
            case 'overview':
                return <OverviewView timeRange={timeRange} />;
            case 'sales':
                return <SalesPerformanceView timeRange={timeRange} />;
            case 'inventory':
                return <InventoryHealthView />;
            case 'custom':
                return <CustomView />;
            default:
                return <OverviewView timeRange={timeRange} />;
        }
    };

    return (
        <DashboardLayout currentView={currentView} onViewChange={setCurrentView} timeRange={timeRange} onTimeRangeChange={setTimeRange}>
            <ErrorBoundary>
                {renderView()}
            </ErrorBoundary>
        </DashboardLayout>
    );
};

export default Dashboard;
