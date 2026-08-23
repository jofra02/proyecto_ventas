import { useNotification } from '../context/NotificationContext';
import { useLanguage } from '../i18n/LanguageContext';

/**
 * Universal delete-with-confirm hook.
 *
 * Returns `confirmDelete(deleteFn, opts)` that:
 *   1. Shows a window.confirm with `opts.confirmMessage`.
 *   2. Calls `deleteFn()`.
 *   3. On 200: green toast (`opts.successMessage`) and runs `opts.onSuccess`.
 *   4. On 409 with `references` payload: shows an alert listing the counts and a
 *      hint to remove those references first.
 *   5. On any other error: red toast with the backend `detail` if available.
 */
export const useDeleteWithConfirm = () => {
    const { showNotification } = useNotification();
    const { t } = useLanguage();

    const confirmDelete = async (deleteFn, {
        confirmMessage,
        successMessage = t('Deleted successfully'),
        onSuccess,
    } = {}) => {
        if (confirmMessage && !window.confirm(confirmMessage)) return false;
        try {
            await deleteFn();
            showNotification(successMessage, 'success');
            if (onSuccess) onSuccess();
            return true;
        } catch (err) {
            const status = err.response?.status;
            const detail = err.response?.data?.detail;

            // 409 Conflict with structured references
            if (status === 409 && detail && typeof detail === 'object' && detail.references) {
                const refsText = Object.entries(detail.references)
                    .filter(([, count]) => count > 0)
                    .map(([key, count]) => `  • ${key.replace(/_/g, ' ')}: ${count}`)
                    .join('\n');
                const msg = (detail.message || t('Cannot delete: this item has references.'))
                    + '\n\n' + t('Existing references:') + '\n' + refsText
                    + '\n\n' + t('To delete, remove those references first.');
                window.alert(msg);
                return false;
            }

            // 403 / 422 / generic
            const fallback = (typeof detail === 'string' && detail)
                || detail?.message
                || t('Delete failed');
            showNotification(fallback, 'error');
            return false;
        }
    };

    return { confirmDelete };
};
