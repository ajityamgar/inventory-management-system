import React from 'react'
import { Package, BarChart3, Users, ShoppingCart } from 'lucide-react'

function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="text-center mb-12">
          <div className="flex justify-center mb-6">
            <div className="w-16 h-16 bg-gradient-to-r from-blue-500 to-purple-600 rounded-xl flex items-center justify-center">
              <Package className="w-8 h-8 text-white" />
            </div>
          </div>
          <h1 className="text-4xl font-bold text-gray-900 mb-4">
            Inventory Management System
          </h1>
          <p className="text-xl text-gray-600 max-w-2xl mx-auto">
            Complete inventory and stock management solution with real-time tracking, 
            sales management, and comprehensive reporting.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mb-12">
          <div className="bg-white rounded-xl shadow-sm p-6 hover:shadow-md transition-shadow">
            <div className="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center mb-4">
              <Package className="w-6 h-6 text-blue-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Product Management</h3>
            <p className="text-gray-600">
              Add, edit, and manage your inventory with barcode support and image uploads.
            </p>
          </div>

          <div className="bg-white rounded-xl shadow-sm p-6 hover:shadow-md transition-shadow">
            <div className="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center mb-4">
              <BarChart3 className="w-6 h-6 text-green-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Stock Tracking</h3>
            <p className="text-gray-600">
              Real-time stock monitoring with low stock alerts and movement history.
            </p>
          </div>

          <div className="bg-white rounded-xl shadow-sm p-6 hover:shadow-md transition-shadow">
            <div className="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center mb-4">
              <ShoppingCart className="w-6 h-6 text-purple-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Sales Management</h3>
            <p className="text-gray-600">
              Process sales orders with automatic stock updates and invoice generation.
            </p>
          </div>
        </div>

        <div className="text-center">
          <div className="bg-white rounded-xl shadow-sm p-8">
            <h2 className="text-2xl font-bold text-gray-900 mb-4">
              Access the Flask Application
            </h2>
            <p className="text-gray-600 mb-6">
              The main inventory management system is running on Flask. 
              Click below to access the full application.
            </p>
            <a 
              href="http://localhost:5000" 
              className="inline-flex items-center px-6 py-3 bg-gradient-to-r from-blue-500 to-purple-600 text-white font-medium rounded-lg hover:from-blue-600 hover:to-purple-700 transition-all transform hover:scale-105"
            >
              <Users className="w-5 h-5 mr-2" />
              Open Inventory System
            </a>
          </div>
        </div>
      </div>
    </div>
  )
}

export default App