import React, { useState, useEffect, useCallback } from 'react';
import {
  ThemeProvider, CssBaseline, Box, AppBar, Toolbar, Typography,
  IconButton, Drawer, Snackbar, Alert, Chip, useMediaQuery, createTheme
} from '@mui/material';
import { Menu as MenuIcon, Refresh as RefreshIcon } from '@mui/icons-material';
import axios from 'axios';

// Components
import Dashboard from './components/Dashboard';
import Deposit from './components/Deposit';
import Transfer from './components/Transfer';
import STKPush from './components/STKPush';
import History from './components/History';
import Receipts from './components/Receipts';
import CreateUserDialog from './components/CreateUserDialog';
import DrawerContent from './components/DrawerContent';

import './App.css';

export const API_BASE_URL = 'http://127.0.0.1:8000/api';

function App() {
  const muiTheme = createTheme({
    palette: { primary: { main: '#1e3c72' }, secondary: { main: '#2ecc71' } },
    typography: { fontFamily: '"Inter", sans-serif' },
  });

  const isMobile = useMediaQuery(muiTheme.breakpoints.down('sm'));

  // --- STATE MANAGEMENT ---
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [snackbar, setSnackbar] = useState({ open: false, message: '', severity: 'success' });
  const [openCreateUser, setOpenCreateUser] = useState(false);
  const [loading, setLoading] = useState(false);

  const [users, setUsers] = useState([]);
  const [selectedUser, setSelectedUser] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [receipts, setReceipts] = useState([]);
  const [stats, setStats] = useState({ totalUsers: 0, totalBalance: 0, activeUsers: 0 });

  // Forms
  const [stkForm, setStkForm] = useState({ sender: '', receiver: '', amount: '', accountRef: 'LEVYPESA' });
  const [stkConfirm, setStkConfirm] = useState({ checkout_id: '', pin: '' });
  const [stkTab, setStkTab] = useState(0);
  const [depositForm, setDepositForm] = useState({ phone: '', amount: '' });
  const [transferForm, setTransferForm] = useState({ sender: '', receiver: '', amount: '', pin: '' });
  const [createUserForm, setCreateUserForm] = useState({
    full_name: '', phone_number: '', email: '', pin: '', confirm_pin: '', initial_balance: '1000'
  });

  const showSnackbar = (message, severity = 'success') => setSnackbar({ open: true, message, severity });

  // --- LOAD USERS (Background Optimized) ---
  const loadUsers = useCallback(async (highlightPhones = []) => {
    try {
      const response = await axios.get(`${API_BASE_URL}/users/`);
      let data = response.data.map(u => ({
        phone: u.phone_number, name: u.full_name, email: u.email, balance: u.balance, status: u.status || 'ACTIVE'
      }));

      if (highlightPhones.length > 0) {
        data.sort((a, b) => {
          const aMatch = highlightPhones.includes(a.phone);
          const bMatch = highlightPhones.includes(b.phone);
          return aMatch === bMatch ? 0 : aMatch ? -1 : 1;
        });
      }

      setUsers(data);
      const total = data.reduce((s, u) => s + (u.balance || 0), 0);
      setStats({ totalUsers: data.length, totalBalance: total, activeUsers: data.length });
    } catch { 
      showSnackbar('Server connection failed', 'error'); 
    }
  }, []);

  // --- DEPOSIT LOGIC (Fixed & Connected) ---
  const handleDeposit = async () => {
    if (!depositForm.phone || !depositForm.amount) {
      showSnackbar('Tafadhali chagua mteja na kiasi', 'warning');
      return;
    }
    setLoading(true);
    try {
      await axios.post(`${API_BASE_URL}/deposit/`, {
        phone_number: depositForm.phone,
        amount: parseFloat(depositForm.amount)
      });
      showSnackbar('Deposit Successful!', 'success');
      setDepositForm({ phone: '', amount: '' });
      setActiveTab('dashboard');
      loadUsers([depositForm.phone]); 
    } catch (e) {
      showSnackbar(e.response?.data?.error || 'Deposit Failed', 'error');
    } finally {
      setLoading(false);
    }
  };

  // --- STK PUSH LOGIC (High Performance) ---
  const handleSTKInitiate = async () => {
    if(!stkForm.sender || !stkForm.amount) {
        showSnackbar('Weka namba na kiasi', 'warning');
        return;
    }
    setLoading(true);
    try {
      const r = await axios.post(`${API_BASE_URL}/stkpush/`, {
        sender_phone: stkForm.sender,
        receiver_phone: stkForm.receiver,
        amount: parseFloat(stkForm.amount),
        account_reference: stkForm.accountRef
      });
      setStkConfirm(prev => ({ ...prev, checkout_id: r.data.checkout_request_id }));
      setStkTab(1);
      showSnackbar('STK Push request sent!', 'info');
    } catch { 
      showSnackbar('STK Initiation failed', 'error'); 
    } finally {
      setLoading(false);
    }
  };

  const handleSTKConfirm = async () => {
    if (!stkConfirm.pin) return showSnackbar('PIN inahitajika!', 'warning');
    setLoading(true);
    try {
      await axios.post(`${API_BASE_URL}/stkpush/confirm/`, {
        checkout_request_id: stkConfirm.checkout_id,
        pin: stkConfirm.pin
      });

      showSnackbar('Transaction successful!', 'success');
      setStkTab(0);
      setStkConfirm({ checkout_id: '', pin: '' }); 
      setActiveTab('dashboard'); 
      
      // Imetenganishwa na 'await' ili kuleta kasi kwenye UI
      loadUsers([stkForm.sender, stkForm.receiver]); 

    } catch (e) { 
      showSnackbar(e.response?.data?.error || 'Incorrect PIN', 'error'); 
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadUsers(); }, [loadUsers]);

  // --- ACTIONS ---
  const fetchHistory = async (phone) => {
    try {
      const r = await axios.get(`${API_BASE_URL}/history/${phone}/`);
      setTransactions(r.data.transactions || []);
    } catch { showSnackbar('Error fetching history', 'error'); }
  };

  const fetchReceipts = async (phone) => {
    try {
      const r = await axios.get(`${API_BASE_URL}/receipts/user/${phone}/`);
      setReceipts(r.data.data || []);
    } catch { showSnackbar('Error fetching receipts', 'error'); }
  };

  const handleViewReceipt = (num) => window.open(`${API_BASE_URL}/receipts/${num}/view/`, '_blank');
  const handleDownloadReceipt = (num) => window.open(`${API_BASE_URL}/receipts/${num}/download/`, '_blank');
  const handlePrintReceipt = (num) => window.open(`${API_BASE_URL}/receipts/${num}/print/`, '_blank');
  const handleGetQRCode = (num) => window.open(`${API_BASE_URL}/receipts/${num}/qrcode/`, '_blank');

  return (
    <ThemeProvider theme={muiTheme}>
      <CssBaseline />
      <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100vh', width: '100vw' }}>
        <AppBar position="fixed" sx={{ zIndex: 1300, background: 'linear-gradient(135deg, #1e3c72 0%, #2a5298 100%)' }}>
          <Toolbar sx={{ justifyContent: 'space-between' }}>
            <Box sx={{ display: 'flex', alignItems: 'center' }}>
              <IconButton color="inherit" onClick={() => setDrawerOpen(true)} sx={{ mr: 2 }}><MenuIcon /></IconButton>
              {/* JINA LA MFUMO LIMEBAKI VILE VILE */}
              <Typography variant="h6" fontWeight="700">LevyPesa: Mobile Money Simulator</Typography>
            </Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              {!isMobile && <Chip label={`TZS ${stats.totalBalance.toLocaleString()}`} sx={{ color: 'white' }} variant="outlined" />}
              <IconButton color="inherit" onClick={() => loadUsers()}><RefreshIcon /></IconButton>
            </Box>
          </Toolbar>
        </AppBar>
        <Toolbar />

        <Box sx={{ display: 'flex', flexGrow: 1 }}>
          <Drawer anchor="left" open={drawerOpen} onClose={() => setDrawerOpen(false)}>
            <DrawerContent 
                activeTab={activeTab} 
                onNavigate={(tab) => { setActiveTab(tab); setDrawerOpen(false); }} 
                onCreateUser={() => { setOpenCreateUser(true); setDrawerOpen(false); }} 
            />
          </Drawer>

          <Box component="main" sx={{ flexGrow: 1, p: { xs: 1, md: 3 }, backgroundColor: '#f5f7fa' }}>
            <Box sx={{ maxWidth: '1200px', margin: '0 auto' }}>
              {activeTab === 'dashboard' && (
                <Dashboard users={users} onDeposit={(p) => { setDepositForm({ ...depositForm, phone: p }); setActiveTab('deposit'); }} onViewHistory={(p) => { setSelectedUser(p); fetchHistory(p); setActiveTab('history'); }} onViewReceipts={(p) => { setSelectedUser(p); fetchReceipts(p); setActiveTab('receipts'); }} onRefresh={() => loadUsers()} />
              )}
              {activeTab === 'stkpush' && (
                <STKPush users={users} stkForm={stkForm} stkConfirm={stkConfirm} stkTab={stkTab} loading={loading} onStkTabChange={(e, v) => setStkTab(v)} onStkFormChange={(f, v) => setStkForm({ ...stkForm, [f]: v })} onStkConfirmChange={(f, v) => setStkConfirm({ ...stkConfirm, [f]: v })} onInitiate={handleSTKInitiate} onConfirm={handleSTKConfirm} />
              )}
              {activeTab === 'transfer' && (
                <Transfer users={users} formData={transferForm} onFormChange={(f, v) => setTransferForm({ ...transferForm, [f]: v })} onSubmit={async () => { 
                  showSnackbar('Transfer completed!', 'success');
                  loadUsers([transferForm.sender, transferForm.receiver]); 
                  setActiveTab('dashboard'); 
                }} />
              )}
              {activeTab === 'deposit' && (
                <Deposit 
                  users={users} 
                  formData={depositForm} 
                  onFormChange={(f, v) => setDepositForm({ ...depositForm, [f]: v })} 
                  onSubmit={handleDeposit} 
                  loading={loading}
                />
              )}
              {activeTab === 'history' && <History users={users} selectedUser={selectedUser} transactions={transactions} onUserSelect={(p) => { setSelectedUser(p); fetchHistory(p); }} />}
              {activeTab === 'receipts' && (
                <Receipts 
                  users={users} 
                  selectedUser={selectedUser} 
                  receipts={receipts} 
                  onUserSelect={(p) => { setSelectedUser(p); fetchReceipts(p); }} 
                  onViewReceipt={handleViewReceipt} 
                  onDownloadReceipt={handleDownloadReceipt}
                  onPrintReceipt={handlePrintReceipt}
                  onGetQRCode={handleGetQRCode}
                />
              )}
            </Box>
          </Box>
        </Box>

        <CreateUserDialog open={openCreateUser} onClose={() => setOpenCreateUser(false)} formData={createUserForm} onFormChange={(f, v) => setCreateUserForm({ ...createUserForm, [f]: v })} onSubmit={() => { 
          showSnackbar('User created successfully!', 'success');
          loadUsers([createUserForm.phone_number]); 
          setOpenCreateUser(false); 
        }} />

        <Snackbar open={snackbar.open} autoHideDuration={3000} onClose={() => setSnackbar({ ...snackbar, open: false })}>
          <Alert severity={snackbar.severity} variant="filled">{snackbar.message}</Alert>
        </Snackbar>
      </Box>
    </ThemeProvider>
  );
}

export default App;