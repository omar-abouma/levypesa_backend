import React from 'react';
import {
  Box,
  Typography,
  List,
  ListItem,
  ListItemButton, // Imeongezwa kwa ajili ya utaratibu mpya
  ListItemIcon,
  ListItemText,
  Divider,
} from '@mui/material';
import {
  Dashboard as DashboardIcon,
  AccountBalance as BalanceIcon,
  Send as SendIcon,
  Payment as PaymentIcon,
  History as HistoryIcon,
  Receipt as ReceiptIcon,
  PersonAdd as PersonAddIcon,
} from '@mui/icons-material';

const DrawerContent = ({ onNavigate, onCreateUser, activeTab }) => {
  return (
    <Box sx={{ width: 280 }}>
      {/* Header ya Drawer */}
      <Box 
        className="drawer-header" 
        sx={{ 
          p: 3, 
          background: 'linear-gradient(135deg, #1e3c72 0%, #2a5298 100%)', 
          color: 'white' 
        }}
      >
        <Typography variant="h6" sx={{ fontWeight: 'bold' }}>LevyPesa</Typography>
        <Typography variant="caption" sx={{ opacity: 0.8 }}>Mobile Money Simulator</Typography>
      </Box>

      <List sx={{ p: 1 }}>
        {/* Dashboard */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'dashboard'} 
            onClick={() => onNavigate('dashboard')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><DashboardIcon color={activeTab === 'dashboard' ? 'primary' : 'inherit'} /></ListItemIcon>
            <ListItemText primary="Dashboard" />
          </ListItemButton>
        </ListItem>

        {/* Deposit */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'deposit'} 
            onClick={() => onNavigate('deposit')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><BalanceIcon color={activeTab === 'deposit' ? 'primary' : 'inherit'} /></ListItemIcon>
            <ListItemText primary="Deposit" />
          </ListItemButton>
        </ListItem>

        {/* Transfer */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'transfer'} 
            onClick={() => onNavigate('transfer')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><SendIcon color={activeTab === 'transfer' ? 'primary' : 'inherit'} /></ListItemIcon>
            <ListItemText primary="Transfer" />
          </ListItemButton>
        </ListItem>

        {/* STK Push */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'stkpush'} 
            onClick={() => onNavigate('stkpush')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><PaymentIcon color={activeTab === 'stkpush' ? 'primary' : 'inherit'} /></ListItemIcon>
            <ListItemText primary="STK Push" />
          </ListItemButton>
        </ListItem>

        {/* History */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'history'} 
            onClick={() => onNavigate('history')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><HistoryIcon color={activeTab === 'history' ? 'primary' : 'inherit'} /></ListItemIcon>
            <ListItemText primary="History" />
          </ListItemButton>
        </ListItem>

        {/* Receipts */}
        <ListItem disablePadding>
          <ListItemButton 
            selected={activeTab === 'receipts'} 
            onClick={() => onNavigate('receipts')}
            sx={{ borderRadius: '8px', mb: 0.5 }}
          >
            <ListItemIcon><ReceiptIcon sx={{ color: activeTab === 'receipts' ? '#1976d2' : '#4CAF50' }} /></ListItemIcon>
            <ListItemText primary="Receipts" />
          </ListItemButton>
        </ListItem>

        <Divider sx={{ my: 1 }} />

        {/* Create New User */}
        <ListItem disablePadding>
          <ListItemButton 
            onClick={onCreateUser}
            sx={{ borderRadius: '8px', color: '#1e3c72' }}
          >
            <ListItemIcon><PersonAddIcon color="primary" /></ListItemIcon>
            <ListItemText 
                primary="Create New User" 
                primaryTypographyProps={{ fontWeight: '600' }} 
            />
          </ListItemButton>
        </ListItem>
      </List>
    </Box>
  );
};

export default DrawerContent;