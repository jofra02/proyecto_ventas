import React, { useState, useEffect } from 'react';
import { format } from 'date-fns';
import api from '../../services/api';
import { Shield, UserPlus, Pencil, UserMinus, UserCheck, Trash2 } from 'lucide-react';
import CreateUserDrawer from './CreateUserDrawer';
import DataLayout from '../../components/layout/DataLayout';
import StatusBadge from '../../components/common/StatusBadge';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';

const UserList = () => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [editingUser, setEditingUser] = useState(null);

    const fetchUsers = async () => {
        try {
            const res = await api.get('/auth/users');
            setUsers(res.data);
        } catch (err) {
            console.error(err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { fetchUsers(); }, []);

    const onSuccess = () => {
        setIsModalOpen(false);
        setEditingUser(null);
        fetchUsers();
    };

    const handleEdit = (user) => {
        setEditingUser(user);
        setIsModalOpen(true);
    };

    const handleDeactivate = async (user) => {
        if (!window.confirm(t('Are you sure you want to deactivate this user?'))) return;
        try {
            await api.post(`/auth/users/${user.id}/deactivate`);
            showNotification(t('User deactivated successfully'), 'success');
            fetchUsers();
        } catch (err) {
            console.error(err);
            showNotification(err.response?.data?.detail || t('Failed to deactivate user'), 'error');
        }
    };

    const handleReactivate = async (user) => {
        try {
            await api.put(`/auth/users/${user.id}`, { is_active: true });
            showNotification(t('User reactivated successfully'), 'success');
            fetchUsers();
        } catch (err) {
            console.error(err);
            showNotification(err.response?.data?.detail || t('Failed to reactivate user'), 'error');
        }
    };

    const handleDelete = async (user) => {
        if (!window.confirm(t('PERMANENT DELETE: this user will be removed forever. Audit logs are preserved but lose the user reference. Continue?'))) return;
        try {
            await api.delete(`/auth/users/${user.id}`);
            showNotification(t('User deleted successfully'), 'success');
            fetchUsers();
        } catch (err) {
            console.error(err);
            showNotification(err.response?.data?.detail || t('Failed to delete user'), 'error');
        }
    };

    const handleClose = () => {
        setIsModalOpen(false);
        setEditingUser(null);
    };

    return (
        <DataLayout
            title={t("User Management (Staff)")}
            subtitle={t("Manage roles and access permissions")}
            icon={Shield}
            actions={
                <button className="primary-btn" onClick={() => { setEditingUser(null); setIsModalOpen(true); }}>
                    <UserPlus size={18} /> {t('Create User')}
                </button>
            }
        >
            <table className="custom-table">
                <thead>
                    <tr>
                        <th>{t('Username')}</th>
                        <th>{t('Role')}</th>
                        <th>{t('Created At')}</th>
                        <th>{t('Status')}</th>
                        <th>{t('Actions')}</th>
                    </tr>
                </thead>
                <tbody>
                    {loading ? (
                        <tr><td colSpan="5" className="text-center py-8 text-gray-400">{t('Loading users...')}</td></tr>
                    ) : users.length === 0 ? (
                        <tr><td colSpan="5" className="text-center py-8 text-gray-400">{t('No users found.')}</td></tr>
                    ) : users.map(u => (
                        <tr key={u.id}>
                            <td className="font-bold text-gray-900">{u.username}</td>
                            <td>
                                <StatusBadge type={u.role === 'ADMIN' ? 'error' : u.role === 'SUPERVISOR' ? 'warning' : 'info'}>
                                    {t(u.role === 'ADMIN' ? 'Admin (Full Access)' : u.role === 'SUPERVISOR' ? 'Supervisor (Manage Stock)' : 'Employee (POS Access)')}
                                </StatusBadge>
                            </td>
                            <td>{format(new Date(u.created_at || Date.now()), 'dd/MM/yyyy')}</td>
                            <td>
                                <StatusBadge type={u.is_active === false ? 'error' : 'success'}>
                                    {u.is_active === false ? t('Inactive') : t('Active')}
                                </StatusBadge>
                            </td>
                            <td>
                                <div className="flex gap-2">
                                    <button onClick={() => handleEdit(u)} className="text-blue-600 hover:text-blue-800 p-1" title={t('Edit')}>
                                        <Pencil size={16} />
                                    </button>
                                    {u.is_active === false ? (
                                        <button onClick={() => handleReactivate(u)} className="text-green-600 hover:text-green-800 p-1" title={t('Reactivate')}>
                                            <UserCheck size={16} />
                                        </button>
                                    ) : (
                                        <button onClick={() => handleDeactivate(u)} className="text-gray-500 hover:text-gray-700 p-1" title={t('Deactivate')}>
                                            <UserMinus size={16} />
                                        </button>
                                    )}
                                    <button onClick={() => handleDelete(u)} className="text-red-500 hover:text-red-700 p-1" title={t('Delete permanently')}>
                                        <Trash2 size={16} />
                                    </button>
                                </div>
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>

            <CreateUserDrawer
                isOpen={isModalOpen}
                onClose={handleClose}
                onSuccess={onSuccess}
                initialData={editingUser}
            />
        </DataLayout>
    );
};

export default UserList;
