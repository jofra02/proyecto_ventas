import React, { useState, useEffect } from 'react';
import api from '../../services/api';
import Drawer from '../../components/common/Drawer';
import { useLanguage } from '../../i18n/LanguageContext';
import PermissionSelector from './PermissionSelector';
import { useNotification } from '../../context/NotificationContext';

const CreateUserDrawer = ({ isOpen, onClose, onSuccess, initialData }) => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const isEditMode = !!initialData;
    const [formData, setFormData] = useState({
        username: '',
        password: '',
        role: 'EMPLOYEE'
    });
    const [permissions, setPermissions] = useState([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        if (isOpen && initialData) {
            setFormData({
                username: initialData.username || '',
                password: '',
                role: initialData.role || 'EMPLOYEE'
            });
            setPermissions(initialData.custom_permissions ? initialData.custom_permissions.split(',').filter(Boolean) : []);
        } else if (isOpen) {
            setFormData({ username: '', password: '', role: 'EMPLOYEE' });
            setPermissions([]);
        }
    }, [isOpen, initialData]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            if (isEditMode) {
                const payload = { username: formData.username, role: formData.role, permissions };
                if (formData.password) {
                    payload.password = formData.password;
                }
                await api.put(`/auth/users/${initialData.id}`, payload);
                showNotification(t("User updated successfully!"), "success");
            } else {
                await api.post('/auth/users', { ...formData, permissions });
                showNotification(t("User created successfully!"), "success");
            }
            onSuccess();
            setFormData({ username: '', password: '', role: 'EMPLOYEE' });
            setPermissions([]);
        } catch (err) {
            console.error(err);
            showNotification(isEditMode ? t("Failed to update user.") : t("Failed to create user. Username might exist."), "error");
        } finally {
            setLoading(false);
        }
    };

    return (
        <Drawer isOpen={isOpen} onClose={onClose} title={isEditMode ? t("Edit User") : t("Create New Staff User")}>
            <form onSubmit={handleSubmit} className="erp-form h-full flex flex-col">
                <div className="flex-1">
                    <div className="input-group">
                        <label>{t('Username')}</label>
                        <input
                            type="text"
                            value={formData.username}
                            onChange={e => setFormData({ ...formData, username: e.target.value })}
                            required
                            placeholder={t("e.g. jdoe")}
                        />
                    </div>

                    <div className="input-group">
                        <label>{t('Password')}{isEditMode && <span className="text-xs text-gray-400 ml-1">({t('leave blank to keep current')})</span>}</label>
                        <input
                            type="password"
                            value={formData.password}
                            onChange={e => setFormData({ ...formData, password: e.target.value })}
                            required={!isEditMode}
                            placeholder="••••••••"
                        />
                    </div>

                    <div className="input-group">
                        <label>{t('Role')}</label>
                        <select
                            value={formData.role}
                            onChange={e => setFormData({ ...formData, role: e.target.value })}
                        >
                            <option value="EMPLOYEE">{t('Employee (POS Access)')}</option>
                            <option value="SUPERVISOR">{t('Supervisor (Manage Stock)')}</option>
                            <option value="ADMIN">{t('Admin (Full Access)')}</option>
                        </select>
                    </div>

                    {formData.role === 'EMPLOYEE' && (
                        <div className="mb-4">
                            <PermissionSelector selected={permissions} onChange={setPermissions} />
                        </div>
                    )}
                </div>

                <div className="pt-4 mt-auto border-t border-gray-100">
                    <button type="submit" className="primary-btn w-full justify-center" disabled={loading}>
                        {loading ? t('Saving...') : isEditMode ? t('Update User') : t('Create User')}
                    </button>
                </div>
            </form>
        </Drawer>
    );
};

export default CreateUserDrawer;
