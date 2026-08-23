import React, { useState, useEffect } from 'react';
import { Plus, Pencil, Trash2, Tag } from 'lucide-react';
import { categoryService } from './services/categoryService';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';
import { useDeleteWithConfirm } from '../../hooks/useDeleteWithConfirm';
import DataLayout from '../../components/layout/DataLayout';
import Drawer from '../../components/common/Drawer';
import StatusBadge from '../../components/common/StatusBadge';

const emptyForm = { name: '', description: '', is_active: true };

const CategoryManager = () => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const { confirmDelete } = useDeleteWithConfirm();
    const [categories, setCategories] = useState([]);
    const [loading, setLoading] = useState(true);
    const [isDrawerOpen, setIsDrawerOpen] = useState(false);
    const [editing, setEditing] = useState(null);
    const [formData, setFormData] = useState(emptyForm);

    useEffect(() => {
        fetchCategories();
    }, []);

    const fetchCategories = async () => {
        setLoading(true);
        try {
            const data = await categoryService.list();
            setCategories(data);
        } catch (error) {
            console.error(error);
            showNotification(t('Failed to load categories'), 'error');
        } finally {
            setLoading(false);
        }
    };

    const handleEdit = (cat) => {
        setEditing(cat);
        setFormData({
            name: cat.name,
            description: cat.description || '',
            is_active: cat.is_active !== false,
        });
        setIsDrawerOpen(true);
    };

    const handleCreate = () => {
        setEditing(null);
        setFormData(emptyForm);
        setIsDrawerOpen(true);
    };

    const handleDelete = (cat) => confirmDelete(
        () => categoryService.remove(cat.id),
        {
            confirmMessage: t("Delete category '{{name}}'?", { name: cat.name }),
            successMessage: t('Category deleted'),
            onSuccess: fetchCategories,
        }
    );

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            if (editing) {
                await categoryService.update(editing.id, formData);
                showNotification(t('Category updated'), 'success');
            } else {
                await categoryService.create(formData);
                showNotification(t('Category created'), 'success');
            }
            setIsDrawerOpen(false);
            setEditing(null);
            setFormData(emptyForm);
            fetchCategories();
        } catch (error) {
            const detail = error?.response?.data?.detail;
            const msg = typeof detail === 'string' ? detail : t('Error saving category');
            showNotification(msg, 'error');
        }
    };

    return (
        <DataLayout
            title={t('Product Categories')}
            subtitle={t('Group products to filter and find them faster')}
            icon={Tag}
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
                        <th>{t('Description')}</th>
                        <th>{t('Status')}</th>
                        <th className="text-right">{t('Actions')}</th>
                    </tr>
                </thead>
                <tbody>
                    {loading ? (
                        <tr><td colSpan="4" className="text-center py-8 text-gray-400">{t('Loading...')}</td></tr>
                    ) : categories.length === 0 ? (
                        <tr><td colSpan="4" className="text-center py-8 text-gray-400">{t('No categories found.')}</td></tr>
                    ) : categories.map(c => (
                        <tr key={c.id}>
                            <td className="font-bold text-gray-900">{c.name}</td>
                            <td className="text-gray-600">{c.description || '-'}</td>
                            <td>
                                {c.is_active ? (
                                    <StatusBadge type="success">{t('Active')}</StatusBadge>
                                ) : (
                                    <StatusBadge type="warning">{t('Inactive')}</StatusBadge>
                                )}
                            </td>
                            <td className="text-right">
                                <div className="flex justify-end gap-2">
                                    <button onClick={() => handleEdit(c)} className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-all" title={t('Edit')}>
                                        <Pencil size={16} />
                                    </button>
                                    <button onClick={() => handleDelete(c)} className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-all" title={t('Delete')}>
                                        <Trash2 size={16} />
                                    </button>
                                </div>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>

            <Drawer
                isOpen={isDrawerOpen}
                onClose={() => { setIsDrawerOpen(false); setEditing(null); }}
                title={editing ? t('Edit Category') : t('Add Category')}
            >
                <form onSubmit={handleSubmit} className="p-4 space-y-4">
                    <div className="input-group">
                        <label>{t('Name')}</label>
                        <input
                            type="text"
                            required
                            value={formData.name}
                            onChange={e => setFormData({ ...formData, name: e.target.value })}
                            placeholder={t('e.g. Beverages')}
                        />
                    </div>
                    <div className="input-group">
                        <label>{t('Description')}</label>
                        <input
                            type="text"
                            value={formData.description}
                            onChange={e => setFormData({ ...formData, description: e.target.value })}
                        />
                    </div>
                    <label className="flex items-center gap-2 text-sm text-gray-700">
                        <input
                            type="checkbox"
                            checked={formData.is_active}
                            onChange={e => setFormData({ ...formData, is_active: e.target.checked })}
                            className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                        />
                        {t('Active')}
                    </label>
                    <button type="submit" className="primary-btn w-full justify-center">
                        {editing ? t('Update') : t('Save')}
                    </button>
                </form>
            </Drawer>
        </DataLayout>
    );
};

export default CategoryManager;
