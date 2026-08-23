import React, { useState, useEffect, useRef } from 'react';
import api from '../../services/api';
import { ClipboardList, ScanLine, CheckCircle, Plus, Package } from 'lucide-react';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';
import DataLayout from '../../components/layout/DataLayout';
import StatusBadge from '../../components/common/StatusBadge';
import { PickTaskStatus, ScanResult, getPickTaskStatusBadgeType } from '../../constants/statuses';
import { SaleStatus } from '../../constants/statuses';

const PickingView = () => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const [tasks, setTasks] = useState([]);
    const [loading, setLoading] = useState(true);
    const [activeTask, setActiveTask] = useState(null);
    const [scanResult, setScanResult] = useState(null);
    const [confirmedSales, setConfirmedSales] = useState([]);
    const barcodeRef = useRef(null);

    const fetchTasks = async () => {
        try {
            const res = await api.get('/picking/tasks');
            setTasks(res.data);
        } catch (err) {
            console.error(err);
        } finally {
            setLoading(false);
        }
    };

    const fetchConfirmedSales = async () => {
        try {
            const res = await api.get('/sales/', { params: { limit: 50 } });
            setConfirmedSales(res.data.filter(s => s.status === SaleStatus.CONFIRMED));
        } catch (err) {
            console.error(err);
        }
    };

    useEffect(() => {
        fetchTasks();
        fetchConfirmedSales();
    }, []);

    const createTask = async (saleId) => {
        try {
            await api.post('/picking/tasks', null, { params: { sale_id: saleId } });
            showNotification(t('Pick task created'), 'success');
            fetchTasks();
        } catch (err) {
            showNotification(err.response?.data?.detail || t('Error creating task'), 'error');
        }
    };

    const handleScan = async (e) => {
        if (e.key !== 'Enter') return;
        const barcode = e.target.value.trim();
        if (!barcode || !activeTask) return;

        try {
            const res = await api.post('/picking/scan', {
                task_id: activeTask.id,
                barcode
            });
            setScanResult(res.data);
            if (res.data.status === ScanResult.MATCH) {
                showNotification(`${res.data.product_name}: ${res.data.scanned_qty}/${res.data.required_qty}`, 'success');
            } else if (res.data.status === ScanResult.NOT_FOUND) {
                showNotification(t('Barcode not found'), 'warning');
            } else {
                showNotification(t('Product not in this order'), 'warning');
            }
        } catch (err) {
            showNotification(t('Scan error'), 'error');
        }
        e.target.value = '';
    };

    const completeTask = async (taskId) => {
        try {
            const res = await api.post(`/picking/tasks/${taskId}/complete`);
            if (res.data.all_matched) {
                showNotification(t('All items matched! Task completed.'), 'success');
            } else {
                showNotification(t('Task completed with mismatches. Check summary.'), 'warning');
            }
            setActiveTask(null);
            setScanResult(null);
            fetchTasks();
        } catch (err) {
            showNotification(err.response?.data?.detail || t('Error completing task'), 'error');
        }
    };


    return (
        <DataLayout
            title={t('Picking')}
            subtitle={t('Pick & scan items for confirmed orders')}
            icon={ClipboardList}
        >
            {/* Active scan session */}
            {activeTask && (
                <div className="mb-6 bg-blue-50 border border-blue-200 rounded-xl p-6">
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="text-lg font-bold text-blue-800 flex items-center gap-2">
                            <ScanLine size={20} />
                            {t('Scanning Task')} #{activeTask.id} ({t('Sale')} #{activeTask.sale_id})
                        </h3>
                        <div className="flex gap-2">
                            <button
                                onClick={() => completeTask(activeTask.id)}
                                className="bg-green-600 text-white px-4 py-2 rounded-lg font-bold text-sm flex items-center gap-2 hover:bg-green-700"
                            >
                                <CheckCircle size={16} /> {t('Complete Task')}
                            </button>
                            <button
                                onClick={() => { setActiveTask(null); setScanResult(null); }}
                                className="bg-gray-200 text-gray-700 px-4 py-2 rounded-lg font-bold text-sm hover:bg-gray-300"
                            >
                                {t('Close')}
                            </button>
                        </div>
                    </div>
                    <div className="flex items-center gap-4">
                        <input
                            ref={barcodeRef}
                            type="text"
                            className="flex-1 border-2 border-blue-300 rounded-lg px-4 py-3 text-lg focus:border-blue-500 focus:ring-2 focus:ring-blue-200 outline-none"
                            placeholder={t('Scan barcode here...')}
                            onKeyDown={handleScan}
                            autoFocus
                        />
                    </div>
                    {scanResult && (
                        <div className={`mt-3 p-3 rounded-lg text-sm font-medium ${scanResult.status === ScanResult.MATCH ? 'bg-green-100 text-green-800' :
                            scanResult.status === ScanResult.NOT_FOUND ? 'bg-yellow-100 text-yellow-800' :
                                'bg-red-100 text-red-800'
                            }`}>
                            {scanResult.status === ScanResult.MATCH && `${scanResult.product_name}: ${scanResult.scanned_qty} / ${scanResult.required_qty} ${t('scanned')}`}
                            {scanResult.status === ScanResult.NOT_FOUND && t('Barcode not recognized')}
                            {scanResult.status === ScanResult.MISMATCH && `${scanResult.product_name}: ${t('Not in this order')}`}
                        </div>
                    )}
                </div>
            )}

            {/* Create task from confirmed sale */}
            {confirmedSales.length > 0 && (
                <div className="mb-6">
                    <h4 className="text-sm font-bold text-gray-600 uppercase mb-2">{t('Create Pick Task')}</h4>
                    <div className="flex flex-wrap gap-2">
                        {confirmedSales.map(sale => (
                            <button
                                key={sale.id}
                                onClick={() => createTask(sale.id)}
                                className="bg-white border border-gray-200 px-3 py-2 rounded-lg text-sm font-medium hover:bg-gray-50 flex items-center gap-2"
                            >
                                <Plus size={14} /> {t('Sale')} #{sale.id}
                            </button>
                        ))}
                    </div>
                </div>
            )}

            {/* Task list */}
            <table className="custom-table">
                <thead>
                    <tr>
                        <th>{t('Task ID')}</th>
                        <th>{t('Sale')}</th>
                        <th>{t('Status')}</th>
                        <th>{t('Created')}</th>
                        <th>{t('Actions')}</th>
                    </tr>
                </thead>
                <tbody>
                    {loading ? (
                        <tr><td colSpan="5" className="text-center py-8 text-gray-400">{t('Loading...')}</td></tr>
                    ) : tasks.length === 0 ? (
                        <tr><td colSpan="5" className="text-center py-8 text-gray-400">{t('No pick tasks yet.')}</td></tr>
                    ) : tasks.map(task => (
                        <tr key={task.id}>
                            <td className="font-bold">#{task.id}</td>
                            <td>#{task.sale_id}</td>
                            <td>
                                <StatusBadge type={getPickTaskStatusBadgeType(task.status)}>{t(task.status)}</StatusBadge>
                            </td>
                            <td>{task.created_at ? new Date(task.created_at).toLocaleDateString() : '-'}</td>
                            <td>
                                {task.status !== PickTaskStatus.COMPLETED && (
                                    <button
                                        onClick={() => { setActiveTask(task); setScanResult(null); }}
                                        className="text-blue-600 hover:text-blue-800 text-sm font-medium flex items-center gap-1"
                                    >
                                        <ScanLine size={14} /> {t('Scan')}
                                    </button>
                                )}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </DataLayout>
    );
};

export default PickingView;
