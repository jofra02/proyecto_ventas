import React, { useState, useEffect } from 'react';
import api from '../../services/api';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';
import { useDeleteWithConfirm } from '../../hooks/useDeleteWithConfirm';
import DataLayout from '../../components/layout/DataLayout';
import Drawer from '../../components/common/Drawer';

const CostCategoryManager = () => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const { confirmDelete } = useDeleteWithConfirm();
    const [categories, setCategories] = useState([]);
    const [isDrawerOpen, setIsDrawerOpen] = useState(false);
    const [editingCategory, setEditingCategory] = useState(null);
    const [formData, setFormData] = useState({ name: '', description: '', default_type: 'fixed_amount' });

    useEffect(() => {
        fetchCategories();
    }, []);

    const fetchCategories = async () => {
        try {
            const res = await api.get('/finance/categories/');
            setCategories(res.data);
        } catch (error) {
            console.error(error);
        }
    };

    const handleEdit = (cat) => {
        setEditingCategory(cat);
        setFormData({ name: cat.name, description: cat.description || '', default_type: cat.default_type || 'fixed_amount' });
        setIsDrawerOpen(true);
    };

    const handleCreate = () => {
        setEditingCategory(null);
        setFormData({ name: '', description: '', default_type: 'fixed_amount' });
        setIsDrawerOpen(true);
    };

    const handleDelete = (cat) => confirmDelete(
        () => api.delete(`/finance/categories/${cat.id}`),
        {
            confirmMessage: t("Delete cost category '{{name}}'?", { name: cat.name }),
            successMessage: t('Category deleted'),
            onSuccess: fetchCategories,
        }
    );

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            if (editingCategory) {
                await api.put(`/finance/categories/${editingCategory.id}`, formData);
                showNotification(t("Category updated"), "success");
            } else {
                await api.post('/finance/categories/', formData);
                showNotification(t("Category created"), "success");
            }
            setIsDrawerOpen(false);
            setEditingCategory(null);
            fetchCategories();
            setFormData({ name: '', description: '', default_type: 'fixed_amount' });
        } catch (error) {
            showNotification(t("Error saving category"), "error");
        }
    };

    return (
        <DataLayout
            title={t('Cost Categories')}
            subtitle={t('Manage types of costs (Freight, Taxes, etc.)')}
            actions={
                <button onClick={handleCreate} className="primary-btn">
                    <Plus size={18} /> {t('Add Category')}
                </button>
            }
        >
            <table className="custom-table">
                <thead>
                    <tr>
                        <th>{t('Name')}</th>
                        <th>{t('Type')}</th>
                        <th>{t('Description')}</th>
                        <th>{t('Actions')}</th>
                    </tr>
                </thead>
                <tbody>
                    {categories.map(c => (
                        <tr key={c.id}>
                            <td className="font-bold">{c.name}</td>
                            <td>{c.default_type === 'fixed_amount' ? t('Fixed Amount ($)') : t('Percentage (%)')}</td>
                            <td>{c.description || '-'}</td>
                            <td>
                                <div className="flex gap-2">
                                    <button onClick={() => handleEdit(c)} className="text-blue-600 hover:text-blue-800 p-1" title={t('Edit')}>
                                        <Pencil size={16} />
                                    </button>
                                    <button onClick={() => handleDelete(c)} className="text-red-500 hover:text-red-700 p-1" title={t('Delete')}>
                                        <Trash2 size={16} />
                                    </button>
                                </div>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>

            <Drawer isOpen={isDrawerOpen} onClose={() => { setIsDrawerOpen(false); setEditingCategory(null); }} title={editingCategory ? t('Edit Cost Category') : t('Add Cost Category')}>
                <form onSubmit={handleSubmit} className="p-4 space-y-4">
                    <div className="input-group">
                        <label>{t('Name')}</label>
                        <input type="text" required value={formData.name} onChange={e => setFormData({ ...formData, name: e.target.value })} />
                    </div>
                    <div className="input-group">
                        <label>{t('Type')}</label>
                        <select value={formData.default_type} onChange={e => setFormData({ ...formData, default_type: e.target.value })}>
                            <option value="fixed_amount">{t('Fixed Amount ($)')}</option>
                            <option value="percentage_of_base">{t('Percentage of Base Cost (%)')}</option>
                        </select>
                    </div>
                    <div className="input-group">
                        <label>{t('Description')}</label>
                        <input type="text" value={formData.description} onChange={e => setFormData({ ...formData, description: e.target.value })} />
                    </div>
                    <button type="submit" className="primary-btn w-full justify-center">{editingCategory ? t('Update') : t('Save')}</button>
                </form>
            </Drawer>
        </DataLayout>
    );
};

export default CostCategoryManager;
