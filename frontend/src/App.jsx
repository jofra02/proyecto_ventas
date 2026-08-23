import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './hooks/useAuth'
import AppShell from './components/layout/Shell'
import ProductList from './features/catalog/ProductList'
import CategoryManager from './features/catalog/CategoryManager'
import Login from './features/iam/Login'
import Dashboard from './features/dashboard/Dashboard'
import POS from './features/sales/POS'
import RequireRole from './components/auth/RequireRole'
import StockList from './features/inventory/StockList'
import SalesHistory from './features/sales/SalesHistory'
import CustomerList from './features/crm/CustomerList'
import CustomerAccount from './features/crm/CustomerAccount'
import InvoiceList from './features/invoicing/InvoiceList'
import FinanceView from './features/finance/FinanceView'
import UserList from './features/iam/UserList'
import SettingsView from './features/admin/views/SettingsView'
import SupplierList from './features/suppliers/SupplierList'
import PickingView from './features/picking/PickingView'
import { LanguageProvider } from './i18n/LanguageContext'
import { NotificationProvider } from './context/NotificationContext'
import { PrintProvider } from './context/PrintContext'

const Protected = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <div className="h-screen w-screen flex items-center justify-center">Loading Application...</div>;
  return user ? children : <Navigate to="/login" />;
};

function App() {
  return (
    <LanguageProvider>
      <NotificationProvider>
        <PrintProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/pos" element={
              <Protected>
                <RequireRole roles={['ADMIN', 'SUPERVISOR', 'EMPLOYEE']}>
                  <POS />
                </RequireRole>
              </Protected>
            } />
            <Route path="/*" element={
              <Protected>
                <RequireRole roles={['ADMIN', 'SUPERVISOR']}>
                  <AppShell>
                    <Routes>
                      <Route path="/" element={<Dashboard />} />
                      <Route path="users" element={<RequireRole roles={['ADMIN']}><UserList /></RequireRole>} />
                      <Route path="admin/settings" element={<RequireRole roles={['ADMIN']}><SettingsView /></RequireRole>} />
                      <Route path="invoicing" element={<RequireRole roles={['ADMIN']}><InvoiceList /></RequireRole>} />
                      <Route path="finance" element={<FinanceView />} />
                      <Route path="catalog" element={<ProductList />} />
                      <Route path="catalog/categories" element={<CategoryManager />} />
                      <Route path="inventory" element={<StockList />} />
                      <Route path="sales" element={<SalesHistory />} />
                      <Route path="customers" element={<CustomerList />} />
                      <Route path="customers/:id/account" element={<CustomerAccount />} />
                      <Route path="suppliers" element={<SupplierList />} />
                      <Route path="picking" element={<PickingView />} />
                      <Route path="*" element={<Navigate to="/" />} />
                    </Routes>
                  </AppShell>
                </RequireRole>
              </Protected>
            } />
          </Routes>
        </PrintProvider>
      </NotificationProvider>
    </LanguageProvider>
  )
}

export default App
