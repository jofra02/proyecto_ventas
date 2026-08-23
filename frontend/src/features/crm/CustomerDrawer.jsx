import React, { useState, useEffect } from 'react';
import Drawer from '../../components/common/Drawer';
import { crmService } from './services/crmService';
import { useLanguage } from '../../i18n/LanguageContext';
import { useNotification } from '../../context/NotificationContext';
import { isValidTaxId } from '../../utils/validators';

const CustomerDrawer = ({ isOpen, onClose, customer, onSuccess }) => {
    const { t } = useLanguage();
    const { showNotification } = useNotification();
    const [formData, setFormData] = useState({ name: '', tax_id: '', email: '', phone: '', address: '' });
    const [loading, setLoading] = useState(false);
    const taxIdValid = isValidTaxId(formData.tax_id);

    useEffect(() => {
        if (customer) {
            setFormData({
                name: customer.name,
                tax_id: customer.tax_id || '',
                email: customer.email || '',
                phone: customer.phone || '',
                address: customer.address || ''
            });
        } else {
            setFormData({ name: '', tax_id: '', email: '', phone: '', address: '' });
        }
    }, [customer, isOpen]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!taxIdValid) {
            showNotification(t("Tax ID must be a valid CUIT (11 digits) or DNI (7-8 digits)"), "error");
            return;
        }
        setLoading(true);
        try {
            if (customer) {
                await crmService.update(customer.id, formData);
            } else {
                await crmService.create(formData);
            }
            onSuccess();
        } catch (err) {
            console.error(err);
            const detail = err.response?.data?.detail;
            const msg = Array.isArray(detail) ? detail.map(d => d.msg).join('; ') : (detail || t("Error saving customer"));
            showNotification(msg, "error");
        } finally {
            setLoading(false);
        }
    };

    return (
        <Drawer isOpen={isOpen} onClose={onClose} title={customer ? t("Edit Customer") : t("New Customer")} size="md">
            <form onSubmit={handleSubmit} className="h-full flex flex-col">
                <div className="flex-1 space-y-4">
                    <div className="input-group">
                        <label>{t('Full Name')}</label>
                        <input
                            type="text"
                            value={formData.name}
                            onChange={e => setFormData({ ...formData, name: e.target.value })}
                            required
                            autoFocus
                            placeholder={t("e.g. Acme Corp")}
                        />
                    </div>

                    <div className="input-group">
                        <label>{t('Tax ID (CUIT/DNI)')}</label>
                        <input
                            type="text"
                            value={formData.tax_id}
                            onChange={e => setFormData({ ...formData, tax_id: e.target.value })}
                            placeholder={t("e.g. 20-12345678-9 or 12345678")}
                            className={!taxIdValid ? 'border-red-500 focus:border-red-500' : ''}
                        />
                        {!taxIdValid && (
                            <p className="text-xs text-red-600 mt-1">
                                {t("Invalid CUIT/DNI format")}
                            </p>
                        )}
                    </div>

                    <div className="input-group">
                        <label>{t('Email Address')}</label>
                        <input
                            type="email"
                            value={formData.email}
                            onChange={e => setFormData({ ...formData, email: e.target.value })}
                            placeholder={t("Optional")}
                        />
                    </div>

                    <div className="input-group">
                        <label>{t('Phone')}</label>
                        <input
                            type="text"
                            value={formData.phone}
                            onChange={e => setFormData({ ...formData, phone: e.target.value })}
                            placeholder={t("Optional")}
                        />
                    </div>

                    <div className="input-group">
                        <label>{t('Address')}</label>
                        <input
                            type="text"
                            value={formData.address}
                            onChange={e => setFormData({ ...formData, address: e.target.value })}
                            placeholder={t("Optional")}
                        />
                    </div>
                </div>

                <div className="pt-4 mt-auto border-t border-gray-100">
                    <button type="submit" className="primary-btn w-full justify-center" disabled={loading || !taxIdValid}>
                        {loading ? t('Saving...') : t('Save Customer')}
                    </button>
                </div>
            </form>
        </Drawer>
    );
};

export default CustomerDrawer;
